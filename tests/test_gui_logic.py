from __future__ import annotations

from tasmota_update.gui import logic
from tasmota_update.models import DeviceStatus


def test_is_valid_ip_accepts_valid_addresses() -> None:
    assert logic.is_valid_ip("192.168.1.5")
    assert logic.is_valid_ip("  10.0.0.1  ")


def test_is_valid_ip_rejects_invalid_input() -> None:
    assert not logic.is_valid_ip("not-an-ip")
    assert not logic.is_valid_ip("999.1.1.1")
    assert not logic.is_valid_ip("")


def test_status_label_and_color_cover_all_statuses() -> None:
    for status in DeviceStatus:
        assert logic.status_label(status)
        assert logic.status_color(status).startswith("#")


def test_device_display_name_with_and_without_module_name() -> None:
    assert logic.device_display_name("10.0.0.5", "") == "10.0.0.5"
    assert logic.device_display_name("10.0.0.5", "Plug 1") == "10.0.0.5  (Plug 1)"


def test_firmware_display_shows_version_when_authenticated() -> None:
    result = logic.firmware_display(
        DeviceStatus.ONLINE, needs_auth=False, firmware_version="13.4.0"
    )

    assert result == "13.4.0"


def test_firmware_display_shows_hint_when_auth_needed() -> None:
    result = logic.firmware_display(DeviceStatus.ONLINE, needs_auth=True, firmware_version="")

    assert "credentials" in result


def test_firmware_display_empty_when_not_online() -> None:
    assert logic.firmware_display(DeviceStatus.OFFLINE, needs_auth=False, firmware_version="") == ""
    assert logic.firmware_display(DeviceStatus.UNKNOWN, needs_auth=False, firmware_version="") == ""


def test_firmware_display_placeholder_when_version_missing() -> None:
    result = logic.firmware_display(DeviceStatus.ONLINE, needs_auth=False, firmware_version="")

    assert result == "-"


def test_auth_gated_button_state_disabled_when_auth_needed() -> None:
    result = logic.auth_gated_button_state(DeviceStatus.ONLINE, needs_auth=True)

    assert result == "disabled"


def test_auth_gated_button_state_enabled_when_auth_ok() -> None:
    result = logic.auth_gated_button_state(DeviceStatus.ONLINE, needs_auth=False)

    assert result == "normal"


def test_auth_gated_button_state_disabled_when_offline() -> None:
    result = logic.auth_gated_button_state(DeviceStatus.OFFLINE, needs_auth=False)

    assert result == "disabled"


def test_auth_gated_button_state_disabled_when_unknown() -> None:
    result = logic.auth_gated_button_state(DeviceStatus.UNKNOWN, needs_auth=False)

    assert result == "disabled"


def test_update_button_disabled_when_auth_needed() -> None:
    result = logic.update_button_state(
        DeviceStatus.ONLINE, needs_auth=True, firmware_version="13.4.0", latest_version="14.4.0"
    )

    assert result == "disabled"


def test_update_button_disabled_when_offline() -> None:
    result = logic.update_button_state(
        DeviceStatus.OFFLINE,
        needs_auth=False,
        firmware_version="13.4.0",
        latest_version="14.4.0",
    )

    assert result == "disabled"


def test_update_button_disabled_when_unknown() -> None:
    result = logic.update_button_state(
        DeviceStatus.UNKNOWN, needs_auth=False, firmware_version="", latest_version=None
    )

    assert result == "disabled"


def test_update_button_disabled_when_already_latest() -> None:
    result = logic.update_button_state(
        DeviceStatus.ONLINE,
        needs_auth=False,
        firmware_version="14.4.0",
        latest_version="14.4.0",
    )

    assert result == "disabled"


def test_update_button_enabled_when_newer_version_available() -> None:
    result = logic.update_button_state(
        DeviceStatus.ONLINE,
        needs_auth=False,
        firmware_version="13.4.0",
        latest_version="14.4.0",
    )

    assert result == "normal"


def test_update_button_enabled_when_latest_version_unknown() -> None:
    result = logic.update_button_state(
        DeviceStatus.ONLINE, needs_auth=False, firmware_version="13.4.0", latest_version=None
    )

    assert result == "normal"


def test_update_button_enabled_when_firmware_version_unknown() -> None:
    result = logic.update_button_state(
        DeviceStatus.ONLINE, needs_auth=False, firmware_version="", latest_version="14.4.0"
    )

    assert result == "normal"


def test_is_valid_ip_rejects_ipv6() -> None:
    assert not logic.is_valid_ip("fe80::1")
