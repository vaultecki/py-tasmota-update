"""Pure helper functions used by the GUI, kept free of Tkinter for testability."""

from __future__ import annotations

import ipaddress

from tasmota_update.models import DeviceStatus

STATUS_LABELS: dict[DeviceStatus, str] = {
    DeviceStatus.ONLINE: "erreichbar",
    DeviceStatus.OFFLINE: "nicht erreichbar",
    DeviceStatus.UNKNOWN: "unbekannt",
}

STATUS_COLORS: dict[DeviceStatus, str] = {
    DeviceStatus.ONLINE: "#2e7d32",
    DeviceStatus.OFFLINE: "#c62828",
    DeviceStatus.UNKNOWN: "#9e9e9e",
}


def is_valid_ip(text: str) -> bool:
    try:
        ipaddress.ip_address(text.strip())
    except ValueError:
        return False
    return True


def status_label(status: DeviceStatus) -> str:
    return STATUS_LABELS[status]


def status_color(status: DeviceStatus) -> str:
    return STATUS_COLORS[status]


def device_display_name(ip: str, module_name: str) -> str:
    return f"{ip}  ({module_name})" if module_name else ip


def firmware_display(status: DeviceStatus, needs_auth: bool, firmware_version: str) -> str:
    """What to show in the firmware column: version, an auth hint, or nothing."""
    if status != DeviceStatus.ONLINE:
        return ""
    if needs_auth:
        return "Zugangsdaten prüfen"
    return firmware_version or "-"


def auth_gated_button_state(needs_auth: bool) -> str:
    """Tk widget state for buttons that require working credentials to succeed."""
    return "disabled" if needs_auth else "normal"
