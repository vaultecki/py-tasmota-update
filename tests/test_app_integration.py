from __future__ import annotations

import os
import threading
import tkinter as tk
from collections.abc import Iterator
from pathlib import Path

import pytest

from tasmota_update import firmware_check, scanner, tasmota_client
from tasmota_update.gui import dialogs
from tasmota_update.gui.app import TasmotaApp, _Event
from tasmota_update.models import Device, DeviceCredentials, DeviceStatus, StoreData, TasmotaResult

pytestmark = pytest.mark.skipif(
    not os.environ.get("DISPLAY"),
    reason="requires a display to create real Tk widgets",
)


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TasmotaApp]:
    # TasmotaApp triggers a real network scan and a GitHub version check on
    # startup; stub both out so tests don't hit the network or race a
    # background thread.
    monkeypatch.setattr(scanner, "scan_network", lambda *args, **kwargs: [])
    monkeypatch.setattr(firmware_check, "fetch_latest_version", lambda *args, **kwargs: None)

    threads_before = set(threading.enumerate())
    root = tk.Tk()
    root.withdraw()
    application = TasmotaApp(
        root, StoreData(), "unused-password", store_path=tmp_path / "store.enc"
    )
    # Let the startup workers finish so their events can't interfere with a test.
    for thread in set(threading.enumerate()) - threads_before:
        thread.join(timeout=5)
    application._poll_queue()
    yield application
    root.destroy()


def test_update_device_row_creates_row_for_previously_unknown_device(app: TasmotaApp) -> None:
    """Regression test: scan/refresh results for new IPs must not KeyError.

    _update_device_row used to write self.devices[ip] before checking
    whether a row already existed, which made _ensure_device's own
    "ip not in self.devices" guard a no-op and skip row creation.
    """
    device = Device(ip="10.0.0.5", status=DeviceStatus.ONLINE)

    app._update_device_row(device)

    assert "10.0.0.5" in app.rows
    assert app.devices["10.0.0.5"].status == DeviceStatus.ONLINE


def test_update_device_row_updates_existing_row(app: TasmotaApp) -> None:
    app._ensure_device("10.0.0.6")

    app._update_device_row(Device(ip="10.0.0.6", status=DeviceStatus.ONLINE))

    assert app.devices["10.0.0.6"].status == DeviceStatus.ONLINE
    assert len(app.rows) == 1


def test_on_edit_credentials_saves_and_triggers_refresh(
    app: TasmotaApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    new_creds = DeviceCredentials(username="admin", password="secret")
    monkeypatch.setattr(dialogs, "ask_credentials", lambda *args, **kwargs: new_creds)

    refreshed_ips: list[str] = []
    monkeypatch.setattr(app, "_refresh_one", refreshed_ips.append)

    app._on_edit_credentials("10.0.0.7")

    assert app.credentials["10.0.0.7"] == new_creds
    assert refreshed_ips == ["10.0.0.7"]


def test_on_edit_credentials_cancelled_does_not_refresh(
    app: TasmotaApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(dialogs, "ask_credentials", lambda *args, **kwargs: None)

    refreshed_ips: list[str] = []
    monkeypatch.setattr(app, "_refresh_one", refreshed_ips.append)

    app._on_edit_credentials("10.0.0.7")

    assert "10.0.0.7" not in app.credentials
    assert refreshed_ips == []


def test_app_triggers_scan_on_startup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scan_calls: list[bool] = []
    monkeypatch.setattr(TasmotaApp, "_on_scan", lambda self: scan_calls.append(True))
    monkeypatch.setattr(firmware_check, "fetch_latest_version", lambda *args, **kwargs: None)

    root = tk.Tk()
    root.withdraw()
    try:
        TasmotaApp(root, StoreData(), "unused-password", store_path=tmp_path / "store.enc")
    finally:
        root.destroy()

    assert scan_calls == [True]


def test_update_and_config_buttons_disabled_when_auth_needed(app: TasmotaApp) -> None:
    app._update_device_row(Device(ip="10.0.0.8", status=DeviceStatus.ONLINE, needs_auth=True))

    row = app.rows["10.0.0.8"]
    assert str(row.update_button["state"]) == "disabled"
    assert str(row.config_button["state"]) == "disabled"


def test_update_and_config_buttons_enabled_once_authenticated(app: TasmotaApp) -> None:
    app._update_device_row(Device(ip="10.0.0.8", status=DeviceStatus.ONLINE, needs_auth=True))
    app._update_device_row(Device(ip="10.0.0.8", status=DeviceStatus.ONLINE, needs_auth=False))

    row = app.rows["10.0.0.8"]
    assert str(row.update_button["state"]) == "normal"
    assert str(row.config_button["state"]) == "normal"


def test_buttons_disabled_while_status_unknown(app: TasmotaApp) -> None:
    app._ensure_device("10.0.0.215")

    row = app.rows["10.0.0.215"]
    assert app.devices["10.0.0.215"].status == DeviceStatus.UNKNOWN
    assert str(row.update_button["state"]) == "disabled"
    assert str(row.config_button["state"]) == "disabled"


def test_scan_updates_known_but_unreachable_device_to_offline(
    app: TasmotaApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression test for a device known from stored credentials that is
    currently powered off / unreachable.

    scan_network used to only report devices it found ONLINE, so a known
    device that didn't answer this scan was silently skipped: its row
    stayed at the initial "unknown" placeholder forever (with buttons
    enabled) instead of flipping to "offline".
    """
    app._ensure_device("10.0.0.215")
    row = app.rows["10.0.0.215"]

    def fake_scan_network(
        hosts: object, credentials_lookup: object = None, on_result: object = None, **kwargs: object
    ) -> list[Device]:
        assert callable(on_result)
        on_result(Device(ip="10.0.0.215", status=DeviceStatus.OFFLINE))
        return []

    monkeypatch.setattr(scanner, "scan_network", fake_scan_network)

    app._scan_worker(["10.0.0.215"])
    app._poll_queue()

    assert app.devices["10.0.0.215"].status == DeviceStatus.OFFLINE
    assert row.status_var.get() == "unreachable"
    assert str(row.update_button["state"]) == "disabled"
    assert str(row.config_button["state"]) == "disabled"


def test_scan_does_not_create_row_for_unknown_offline_ip(
    app: TasmotaApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An IP that isn't already known and doesn't answer must not clutter
    the list - only genuinely discovered (online) devices get a new row."""

    def fake_scan_network(
        hosts: object, credentials_lookup: object = None, on_result: object = None, **kwargs: object
    ) -> list[Device]:
        assert callable(on_result)
        on_result(Device(ip="10.0.0.250", status=DeviceStatus.OFFLINE))
        return []

    monkeypatch.setattr(scanner, "scan_network", fake_scan_network)

    app._scan_worker([])
    app._poll_queue()

    assert "10.0.0.250" not in app.rows


def test_on_latest_version_updates_existing_rows(app: TasmotaApp) -> None:
    app._update_device_row(
        Device(ip="10.0.0.9", status=DeviceStatus.ONLINE, firmware_version="13.4.0")
    )
    row = app.rows["10.0.0.9"]
    assert str(row.update_button["state"]) == "normal"

    app._on_latest_version("13.4.0")

    assert app.latest_firmware_version == "13.4.0"
    assert str(row.update_button["state"]) == "disabled"


def test_device_needs_update_true_when_latest_unknown(app: TasmotaApp) -> None:
    device = Device(ip="10.0.0.9", status=DeviceStatus.ONLINE, firmware_version="13.4.0")

    assert app._device_needs_update(device) is True


def test_device_needs_update_false_when_already_current(app: TasmotaApp) -> None:
    app.latest_firmware_version = "13.4.0"
    device = Device(ip="10.0.0.9", status=DeviceStatus.ONLINE, firmware_version="13.4.0")

    assert app._device_needs_update(device) is False


def test_trigger_upgrade_if_needed_skips_up_to_date_device(
    app: TasmotaApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    app.latest_firmware_version = "13.4.0"
    app.devices["10.0.0.9"] = Device(
        ip="10.0.0.9", status=DeviceStatus.ONLINE, firmware_version="13.4.0"
    )

    upgrade_calls: list[str] = []

    def fake_trigger_upgrade(
        ip: str, credentials: DeviceCredentials | None = None
    ) -> TasmotaResult:
        upgrade_calls.append(ip)
        return TasmotaResult(success=True, message="ok")

    monkeypatch.setattr(tasmota_client, "trigger_upgrade", fake_trigger_upgrade)

    result = app._trigger_upgrade_if_needed("10.0.0.9")

    assert upgrade_calls == []
    assert result.success is True


def test_trigger_upgrade_if_needed_triggers_outdated_device(
    app: TasmotaApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    app.latest_firmware_version = "14.4.0"
    app.devices["10.0.0.9"] = Device(
        ip="10.0.0.9", status=DeviceStatus.ONLINE, firmware_version="13.4.0"
    )

    upgrade_calls: list[str] = []

    def fake_trigger_upgrade(
        ip: str, credentials: DeviceCredentials | None = None
    ) -> TasmotaResult:
        upgrade_calls.append(ip)
        return TasmotaResult(success=True, message="ok")

    monkeypatch.setattr(tasmota_client, "trigger_upgrade", fake_trigger_upgrade)

    result = app._trigger_upgrade_if_needed("10.0.0.9")

    assert upgrade_calls == ["10.0.0.9"]
    assert result.success is True


def test_rows_are_sorted_numerically_by_ip(app: TasmotaApp) -> None:
    for ip in ["10.0.0.20", "10.0.0.3", "10.0.0.100", "10.0.0.2"]:
        app._ensure_device(ip)

    visual_order = [row.ip for row in app._list_frame.pack_slaves()]  # type: ignore[attr-defined]

    assert visual_order == ["10.0.0.2", "10.0.0.3", "10.0.0.20", "10.0.0.100"]


def test_scan_includes_known_devices_outside_local_subnet(
    app: TasmotaApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    scanned: list[str] = []
    monkeypatch.setattr(scanner, "detect_local_ip", lambda: "10.0.0.1")
    monkeypatch.setattr(scanner, "scan_network", lambda hosts, **kwargs: scanned.extend(hosts))

    app._scan_worker(["10.0.0.5", "192.168.7.7"])

    assert "192.168.7.7" in scanned
    assert scanned.count("10.0.0.5") == 1


def test_scan_can_be_restarted_after_worker_failure(
    app: TasmotaApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing_scan(*args: object, **kwargs: object) -> list[Device]:
        raise RuntimeError("boom")

    monkeypatch.setattr(scanner, "scan_network", failing_scan)
    app._scan_running = True

    with pytest.raises(RuntimeError):
        app._scan_worker([])
    app._poll_queue()

    assert app._scan_running is False


def test_late_offline_result_does_not_resurrect_removed_device(app: TasmotaApp) -> None:
    app._queue.put(_Event("scan_progress", Device(ip="10.0.0.5", status=DeviceStatus.OFFLINE)))

    app._poll_queue()

    assert "10.0.0.5" not in app.rows


def test_bulk_update_reports_failures(app: TasmotaApp, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        app, "_trigger_upgrade_if_needed", lambda ip: TasmotaResult(ip == "10.0.0.1", "")
    )

    app._update_all_worker(["10.0.0.1", "10.0.0.2"])
    app._poll_queue()

    assert "1 failed" in app._status_var.get()


def test_rows_with_mixed_ip_versions_can_be_sorted(app: TasmotaApp) -> None:
    app._ensure_device("fe80::1")
    app._ensure_device("10.0.0.2")

    assert set(app.rows) == {"fe80::1", "10.0.0.2"}
