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
