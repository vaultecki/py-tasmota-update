"""Check GitHub for the latest released Tasmota firmware version.

Used to grey out / skip OTA-update triggers for devices that are already
running the latest version.
"""

from __future__ import annotations

import re

import requests

LATEST_RELEASE_URL = "https://api.github.com/repos/arendst/Tasmota/releases/latest"
DEFAULT_TIMEOUT = 5.0

_VERSION_RE = re.compile(r"(\d+(?:\.\d+)*)")


def fetch_latest_version(timeout: float = DEFAULT_TIMEOUT) -> str | None:
    """Return the latest released Tasmota version (e.g. "14.4.0"), or None if unknown.

    Never raises: any network/parsing problem just means "unknown", so
    startup and update-gating degrade gracefully when offline.
    """
    try:
        response = requests.get(LATEST_RELEASE_URL, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return None

    if not isinstance(payload, dict):
        return None
    tag = payload.get("tag_name")
    if not isinstance(tag, str):
        return None

    match = _VERSION_RE.search(tag)
    return match.group(1) if match else None


def parse_version(text: str) -> tuple[int, ...]:
    """Extract a dotted numeric version prefix, e.g. "13.4.0(release-tasmota)" -> (13, 4, 0)."""
    match = _VERSION_RE.search(text)
    if not match:
        return ()
    return tuple(int(part) for part in match.group(1).split("."))


def is_update_available(current_version: str, latest_version: str) -> bool:
    """True if ``latest_version`` is a strictly newer version than ``current_version``."""
    current = parse_version(current_version)
    latest = parse_version(latest_version)
    if not current or not latest:
        return False

    length = max(len(current), len(latest))
    current = current + (0,) * (length - len(current))
    latest = latest + (0,) * (length - len(latest))
    return latest > current
