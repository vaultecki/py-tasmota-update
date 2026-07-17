"""Data model shared across scanner, client, GUI and the encrypted store."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum


class DeviceStatus(Enum):
    """Reachability state of a device as last observed by the app."""

    UNKNOWN = "unknown"
    ONLINE = "online"
    OFFLINE = "offline"


@dataclass(slots=True)
class DeviceCredentials:
    """Optional web-admin credentials for one device.

    Tasmota devices without a configured ``WebPassword`` accept requests
    without authentication, so both fields may be empty.
    """

    username: str = ""
    password: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"username": self.username, "password": self.password}

    @staticmethod
    def from_dict(data: dict[str, str]) -> DeviceCredentials:
        return DeviceCredentials(
            username=data.get("username", ""),
            password=data.get("password", ""),
        )


@dataclass(slots=True)
class Device:
    """A Tasmota device discovered by scanning or added manually."""

    ip: str
    module_name: str = ""
    mac: str = ""
    status: DeviceStatus = DeviceStatus.UNKNOWN
    last_seen: float | None = None
    firmware_version: str = ""
    needs_auth: bool = False

    def mark(self, status: DeviceStatus) -> None:
        self.status = status
        if status == DeviceStatus.ONLINE:
            self.last_seen = time.time()


@dataclass(slots=True)
class DefaultConfig:
    """Common Tasmota settings rolled out as a single Backlog command."""

    mqtt_host: str = ""
    mqtt_port: str = ""
    mqtt_user: str = ""
    mqtt_password: str = ""
    mqtt_topic: str = ""
    ntp_server: str = ""
    timezone: str = ""
    extra_backlog: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "mqtt_host": self.mqtt_host,
            "mqtt_port": self.mqtt_port,
            "mqtt_user": self.mqtt_user,
            "mqtt_password": self.mqtt_password,
            "mqtt_topic": self.mqtt_topic,
            "ntp_server": self.ntp_server,
            "timezone": self.timezone,
            "extra_backlog": self.extra_backlog,
        }

    @staticmethod
    def from_dict(data: dict[str, str]) -> DefaultConfig:
        return DefaultConfig(
            mqtt_host=data.get("mqtt_host", ""),
            mqtt_port=data.get("mqtt_port", ""),
            mqtt_user=data.get("mqtt_user", ""),
            mqtt_password=data.get("mqtt_password", ""),
            mqtt_topic=data.get("mqtt_topic", ""),
            ntp_server=data.get("ntp_server", ""),
            timezone=data.get("timezone", ""),
            extra_backlog=data.get("extra_backlog", ""),
        )


@dataclass(slots=True)
class StoreData:
    """Plaintext content of the encrypted config store."""

    devices: dict[str, DeviceCredentials] = field(default_factory=dict)
    default_config: DefaultConfig = field(default_factory=DefaultConfig)

    def to_dict(self) -> dict[str, object]:
        return {
            "devices": {ip: creds.to_dict() for ip, creds in self.devices.items()},
            "default_config": self.default_config.to_dict(),
        }

    @staticmethod
    def from_dict(data: dict[str, object]) -> StoreData:
        raw_devices = data.get("devices", {})
        devices: dict[str, DeviceCredentials] = {}
        if isinstance(raw_devices, dict):
            for ip, creds in raw_devices.items():
                if isinstance(creds, dict):
                    devices[str(ip)] = DeviceCredentials.from_dict(creds)
        raw_default = data.get("default_config", {})
        default_config = (
            DefaultConfig.from_dict(raw_default)
            if isinstance(raw_default, dict)
            else DefaultConfig()
        )
        return StoreData(devices=devices, default_config=default_config)


@dataclass(slots=True)
class TasmotaResult:
    """Outcome of a single HTTP operation against a Tasmota device."""

    success: bool
    message: str
