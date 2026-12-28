"""Pure helper functions used by the GUI, kept free of Tkinter for testability."""

from __future__ import annotations

import ipaddress

from tasmota_update import firmware_check
from tasmota_update.models import DeviceStatus

STATUS_LABELS: dict[DeviceStatus, str] = {
    DeviceStatus.ONLINE: "reachable",
    DeviceStatus.OFFLINE: "unreachable",
    DeviceStatus.UNKNOWN: "unknown",
}

STATUS_COLORS: dict[DeviceStatus, str] = {
    DeviceStatus.ONLINE: "#2e7d32",
    DeviceStatus.OFFLINE: "#c62828",
    DeviceStatus.UNKNOWN: "#9e9e9e",
}


def is_valid_ip(text: str) -> bool:
    """True for IPv4 addresses, the only kind the scanner and client support."""
    try:
        ipaddress.IPv4Address(text.strip())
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
        return "Check credentials"
    return firmware_version or "-"


def auth_gated_button_state(status: DeviceStatus, needs_auth: bool) -> str:
    """Tk widget state for buttons that need a reachable, authenticated device.

    Disabled unless the device is confirmed online, since anything else
    (unknown/offline) would just fail with a connection error.
    """
    if status != DeviceStatus.ONLINE or needs_auth:
        return "disabled"
    return "normal"


def update_button_state(
    status: DeviceStatus, needs_auth: bool, firmware_version: str, latest_version: str | None
) -> str:
    """Tk widget state for the "Update" button.

    Disabled when the device isn't confirmed online, unauthenticated, or
    when we can positively confirm it already runs the latest known
    Tasmota version. If the version is unknown (e.g. the GitHub check
    failed), fail open on the version check specifically and leave the
    button enabled rather than blocking a legitimate update.
    """
    if status != DeviceStatus.ONLINE or needs_auth:
        return "disabled"
    if (
        latest_version
        and firmware_version
        and not firmware_check.is_update_available(firmware_version, latest_version)
    ):
        return "disabled"
    return "normal"
