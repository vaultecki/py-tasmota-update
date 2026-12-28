"""HTTP client for the Tasmota web/command API.

Tasmota's HTTP API accepts commands via ``GET /cm?cmnd=<command>`` and,
when a ``WebPassword`` is configured on the device, authenticates via the
``user``/``password`` query parameters (not HTTP Basic Auth).
"""

from __future__ import annotations

from typing import Any

import requests

from tasmota_update.models import (
    DefaultConfig,
    Device,
    DeviceCredentials,
    DeviceStatus,
    TasmotaResult,
)

DEFAULT_TIMEOUT = 5.0
SCAN_TIMEOUT = 0.4

# Tasmota only knows a single web user, which is always called "admin".
DEFAULT_USERNAME = "admin"


class TasmotaClientError(Exception):
    """Raised when a Tasmota device cannot be reached or returns an error."""


def _build_params(cmnd: str, credentials: DeviceCredentials | None) -> dict[str, str]:
    params = {"cmnd": cmnd}
    if credentials and (credentials.username or credentials.password):
        params["user"] = credentials.username or DEFAULT_USERNAME
        params["password"] = credentials.password
    return params


def send_command(
    ip: str,
    cmnd: str,
    credentials: DeviceCredentials | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """Send a single command to a Tasmota device and return the parsed JSON body.

    Tasmota answers with HTTP 401 (but a valid JSON body, e.g.
    ``{"WARNING": "Need user=..."}``) when authentication is required but
    missing or wrong. That is a meaningful, parseable response - not a
    transport failure - so the status code is deliberately not checked
    here; callers that need to distinguish "reached but unauthenticated"
    from "command actually executed" should inspect the payload
    (see :func:`raise_if_rejected`).
    """
    url = f"http://{ip}/cm"
    try:
        response = requests.get(url, params=_build_params(cmnd, credentials), timeout=timeout)
        payload = response.json()
    except ValueError as exc:
        raise TasmotaClientError("response was not valid JSON") from exc
    except requests.Timeout as exc:
        raise TasmotaClientError("request timed out") from exc
    except requests.RequestException as exc:
        # Never include str(exc): it contains the full URL and with it the
        # device password, and this message ends up in the GUI.
        raise TasmotaClientError(f"request failed ({type(exc).__name__})") from exc
    if not isinstance(payload, dict):
        raise TasmotaClientError("unexpected response")
    return payload


def is_tasmota_response(payload: dict[str, Any]) -> bool:
    """Heuristic to tell a Tasmota status reply apart from an unrelated HTTP server."""
    return (
        isinstance(payload.get("Status"), dict) or "StatusSNS" in payload or "WARNING" in payload
    )


def raise_if_rejected(payload: dict[str, Any]) -> None:
    """Raise if Tasmota rejected the request.

    Missing/wrong credentials are reported as ``{"WARNING": "..."}`` and
    unsupported or invalid commands as ``{"Command": "Unknown"}`` /
    ``{"Command": "Error"}``, both in an otherwise successfully parsed JSON
    body, so :func:`send_command` alone cannot tell a rejected command
    apart from an executed one.
    """
    if "WARNING" in payload:
        raise TasmotaClientError(str(payload["WARNING"]))
    if payload.get("Command") in ("Unknown", "Error"):
        raise TasmotaClientError(f"command rejected by device ({payload['Command']})")


def probe(
    ip: str, credentials: DeviceCredentials | None = None, timeout: float = SCAN_TIMEOUT
) -> bool:
    """Return True if ``ip`` answers like a Tasmota device."""
    try:
        payload = send_command(ip, "Status", credentials, timeout=timeout)
    except TasmotaClientError:
        return False
    return is_tasmota_response(payload)


def fetch_device(
    ip: str, credentials: DeviceCredentials | None = None, timeout: float = DEFAULT_TIMEOUT
) -> Device:
    """Query full status (StatusALL) and build a Device, marking it online/offline.

    ``Status 0`` returns everything in one request, including ``StatusFWR``
    (firmware version) alongside the basic ``Status`` block. If the device
    answers with an auth WARNING instead, ``needs_auth`` is set so the GUI
    can show a hint instead of a (unavailable) firmware version.
    """
    device = Device(ip=ip)
    try:
        payload = send_command(ip, "Status 0", credentials, timeout=timeout)
    except TasmotaClientError:
        device.mark(DeviceStatus.OFFLINE)
        return device

    if not is_tasmota_response(payload):
        device.mark(DeviceStatus.OFFLINE)
        return device

    if "WARNING" in payload:
        device.needs_auth = True
        device.mark(DeviceStatus.ONLINE)
        return device

    status = payload.get("Status")
    friendly = status.get("FriendlyName") if isinstance(status, dict) else None
    if isinstance(friendly, list):
        friendly = friendly[0] if friendly else None
    if friendly:
        device.module_name = str(friendly)

    firmware = payload.get("StatusFWR")
    version = firmware.get("Version") if isinstance(firmware, dict) else None
    if version:
        device.firmware_version = str(version)

    device.mark(DeviceStatus.ONLINE)
    return device


def trigger_upgrade(ip: str, credentials: DeviceCredentials | None = None) -> TasmotaResult:
    """Trigger an OTA upgrade using the device's currently configured OtaUrl."""
    try:
        payload = send_command(ip, "Upgrade 1", credentials)
        raise_if_rejected(payload)
    except TasmotaClientError as exc:
        return TasmotaResult(success=False, message=str(exc))
    return TasmotaResult(success=True, message=str(payload))


def build_backlog_command(config: DefaultConfig) -> str:
    """Turn a DefaultConfig into a Tasmota ``Backlog`` command string.

    Empty fields are omitted. Returns an empty string if there is nothing
    to apply.

    Raises:
        ValueError: if a field contains ``;``. Backlog uses it to separate
            commands and has no way to escape it, so the rest of the value
            would be executed as a command of its own.
    """
    field_commands = [
        ("MqttHost", config.mqtt_host),
        ("MqttPort", config.mqtt_port),
        ("MqttUser", config.mqtt_user),
        ("MqttPassword", config.mqtt_password),
        ("Topic", config.mqtt_topic),
        ("NtpServer1", config.ntp_server),
        ("Timezone", config.timezone),
    ]
    for name, value in field_commands:
        if ";" in value:
            raise ValueError(f"{name} must not contain ';'")
    commands = [f"{name} {value}" for name, value in field_commands if value]
    if config.extra_backlog.strip():
        commands.append(config.extra_backlog.strip())
    return ";".join(commands)


def apply_default_config(
    ip: str, config: DefaultConfig, credentials: DeviceCredentials | None = None
) -> TasmotaResult:
    """Roll out the default configuration to a device via a single Backlog command."""
    try:
        backlog = build_backlog_command(config)
    except ValueError as exc:
        return TasmotaResult(success=False, message=str(exc))
    if not backlog:
        return TasmotaResult(success=False, message="Default config is empty, nothing to apply")
    try:
        payload = send_command(ip, f"Backlog {backlog}", credentials)
        raise_if_rejected(payload)
    except TasmotaClientError as exc:
        return TasmotaResult(success=False, message=str(exc))
    return TasmotaResult(success=True, message=str(payload))
