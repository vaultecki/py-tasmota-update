"""Guard against the packaging files drifting apart."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]
FLATPAK_DIR = ROOT / "packaging" / "flatpak"
APP_ID = "io.github.vaultecki.py_tasmota_update"


def test_flatpak_wheels_match_pinned_requirements() -> None:
    requirements = (ROOT / "packaging" / "requirements.txt").read_text(encoding="utf-8")
    pinned = {
        (name.replace("-", "_"), version)
        for name, version in re.findall(r"^([\w-]+)==(\S+)$", requirements, re.MULTILINE)
    }
    manifest = (FLATPAK_DIR / f"{APP_ID}.yml").read_text(encoding="utf-8")
    wheels = set(re.findall(r"/([a-z0-9_]+)-([\d.]+)-[^/\s]+\.whl", manifest))

    assert {wheel for wheel in wheels if wheel[0] != "setuptools"} == pinned


def test_metainfo_lists_current_version() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    metainfo = (FLATPAK_DIR / f"{APP_ID}.metainfo.xml").read_text(encoding="utf-8")

    assert f'<release version="{pyproject["project"]["version"]}"' in metainfo
