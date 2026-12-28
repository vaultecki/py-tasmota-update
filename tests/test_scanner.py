from __future__ import annotations

import ipaddress

import pytest

from tasmota_update import scanner, tasmota_client
from tasmota_update.models import Device, DeviceCredentials, DeviceStatus


def test_detect_local_ip_returns_parseable_address() -> None:
    ip = scanner.detect_local_ip()

    # Must not raise - proves it is a syntactically valid IPv4 address.
    ipaddress.ip_address(ip)


def test_subnet_hosts_excludes_network_and_broadcast() -> None:
    hosts = scanner.subnet_hosts("192.168.1.42", prefix=24)

    assert len(hosts) == 254
    assert "192.168.1.0" not in hosts
    assert "192.168.1.255" not in hosts
    assert "192.168.1.1" in hosts
    assert "192.168.1.254" in hosts


def test_subnet_hosts_smaller_prefix() -> None:
    hosts = scanner.subnet_hosts("10.0.0.5", prefix=30)

    assert hosts == ["10.0.0.5", "10.0.0.6"]


def test_scan_network_returns_only_online_devices(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_fetch_device(ip: str, credentials: object, timeout: float) -> Device:
        status = DeviceStatus.ONLINE if ip.endswith(".5") else DeviceStatus.OFFLINE
        return Device(ip=ip, status=status)

    monkeypatch.setattr(tasmota_client, "fetch_device", fake_fetch_device)

    result = scanner.scan_network(["10.0.0.4", "10.0.0.5", "10.0.0.6"])

    assert [d.ip for d in result] == ["10.0.0.5"]


def test_scan_network_invokes_on_result_for_each_online_device(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_fetch_device(ip: str, credentials: object, timeout: float) -> Device:
        return Device(ip=ip, status=DeviceStatus.ONLINE)

    monkeypatch.setattr(tasmota_client, "fetch_device", fake_fetch_device)

    seen: list[str] = []
    scanner.scan_network(["10.0.0.4", "10.0.0.5"], on_result=lambda d: seen.append(d.ip))

    assert sorted(seen) == ["10.0.0.4", "10.0.0.5"]


def test_scan_network_invokes_on_result_for_offline_devices_too(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regression test: callers need offline results too.

    A previously known device that stopped answering must still be
    reported so the GUI can flip its row from "unknown"/stale to
    "offline" instead of silently keeping the old state forever.
    """

    def fake_fetch_device(ip: str, credentials: object, timeout: float) -> Device:
        return Device(ip=ip, status=DeviceStatus.OFFLINE)

    monkeypatch.setattr(tasmota_client, "fetch_device", fake_fetch_device)

    seen: list[str] = []
    scanner.scan_network(["10.0.0.4", "10.0.0.5"], on_result=lambda d: seen.append(d.ip))

    assert sorted(seen) == ["10.0.0.4", "10.0.0.5"]


def test_scan_network_passes_credentials_from_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    seen_credentials: list[DeviceCredentials | None] = []

    def fake_fetch_device(
        ip: str, credentials: DeviceCredentials | None, timeout: float
    ) -> Device:
        seen_credentials.append(credentials)
        return Device(ip=ip, status=DeviceStatus.OFFLINE)

    monkeypatch.setattr(tasmota_client, "fetch_device", fake_fetch_device)

    creds = DeviceCredentials(username="admin", password="secret")
    scanner.scan_network(["10.0.0.4"], credentials_lookup=lambda ip: creds)

    assert seen_credentials == [creds]


def test_subnet_hosts_empty_for_loopback() -> None:
    assert scanner.subnet_hosts("127.0.0.1") == []
