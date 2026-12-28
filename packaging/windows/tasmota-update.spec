# PyInstaller spec, run from the repository root:
#   pyinstaller packaging/windows/tasmota-update.spec
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata

ROOT = Path(SPECPATH).parents[1]
PACKAGE = ROOT / "src" / "tasmota_update"

a = Analysis(
    [str(PACKAGE / "__main__.py")],
    pathex=[str(ROOT / "src")],
    datas=[
        (str(PACKAGE / "assets" / "icon.png"), "tasmota_update/assets"),
        *copy_metadata("tasmota-update"),
    ],
    # Imported from C code, invisible to the static analysis.
    hiddenimports=["_cffi_backend"],
    # Optional imports that must not slip in from the build environment:
    # packaging/collect_licenses.py doesn't cover them.
    excludes=["pip", "setuptools", "typing_extensions"],
)
exe = EXE(
    PYZ(a.pure),
    a.scripts,
    a.binaries,
    a.datas,
    name="tasmota-update",
    icon=str(ROOT / "packaging" / "windows" / "icon.ico"),
    console=False,
    upx=False,
)
