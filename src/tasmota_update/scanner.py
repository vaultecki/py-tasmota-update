"""Discover Tasmota devices on the local network."""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import cast

from tasmota_update import tasmota_client
from tasmota_update.models import Device, DeviceCredentials, DeviceStatus

DEFAULT_PREFIX = 24
DEFAULT_MAX_WORKERS = 50


def detect_local_ip() -> str:
    """Best-effort local IP address used for the default route.

    Opens a UDP socket "connected" to a public address. Since UDP is
    connectionless this sends no packets - it only asks the OS which local
    interface/IP would be used to route there. Falls back to loopback if
    the host has no route at all (e.g. no network connectivity).
    """
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect(("8.8.8.8", 80))
            return cast(str, sock.getsockname()[0])
        except OSError:
            return "127.0.0.1"


def subnet_hosts(local_ip: str, prefix: int = DEFAULT_PREFIX) -> list[str]:
    """All usable host addresses in the network containing ``local_ip``.

    Empty for a loopback address, i.e. when there is no network to scan.
    """
    if ipaddress.ip_address(local_ip).is_loopback:
        return []
    network = ipaddress.ip_network(f"{local_ip}/{prefix}", strict=False)
    return [str(host) for host in network.hosts()]


def scan_network(
    hosts: Iterable[str],
    credentials_lookup: Callable[[str], DeviceCredentials | None] | None = None,
    max_workers: int = DEFAULT_MAX_WORKERS,
    timeout: float = tasmota_client.SCAN_TIMEOUT,
    on_result: Callable[[Device], None] | None = None,
) -> list[Device]:
    """Probe every address in ``hosts`` in parallel, returning reachable Tasmota devices.

    ``on_result`` is invoked (from a worker thread) for *every* probed
    address, online or not - useful for streaming results to a GUI via a
    thread-safe queue instead of waiting for the full scan to finish. A
    device that was already known but no longer answers must still be
    reported so its row can flip to "offline" instead of being silently
    left at its previous/unknown state. Callers that only care
    about newly discovered devices should filter on
    ``device.status == DeviceStatus.ONLINE`` themselves - the returned
    list already does that filtering for the final result.
    """
    found: list[Device] = []

    def _probe(ip: str) -> Device:
        creds = credentials_lookup(ip) if credentials_lookup else None
        return tasmota_client.fetch_device(ip, creds, timeout=timeout)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(_probe, ip): ip for ip in hosts}
        for future in as_completed(futures):
            device = future.result()
            if device.status == DeviceStatus.ONLINE:
                found.append(device)
            if on_result:
                on_result(device)

    return found
