<img src="src/tasmota_update/assets/icon.svg" alt="" width="96" align="right">

# tasmota-update

Scans the local network for Tasmota WiFi plugs and lists them in a Tkinter GUI. For each device
you can see at a glance whether it is reachable and which firmware version it runs, and trigger an
OTA update or roll out a default configuration (MQTT, NTP, timezone, timers, ...). Updates can
also be triggered for all devices at once. Credentials are stored encrypted (Argon2id key
derivation + PyNaCl `SecretBox`).

## Features

- Automatic network scan (the local /24 subnet is detected) on startup and on demand; devices can
  also be added manually by IPv4 address, including ones outside the local subnet.
- Device list sorted by IP, with a status light (reachable / unreachable / unknown).
- Detects whether a device requires credentials (Tasmota `WebPassword`) and shows a hint instead of
  the firmware version until working credentials are stored. The device is re-checked right after
  they are entered. The username may be left empty, in which case Tasmota's default `admin` is used.
- Looks up the latest Tasmota version on GitHub once at startup and disables the "Update" button
  for devices already running it. Without internet access the button stays enabled rather than
  blocking updates by mistake.
- The "Update" and "Default config" buttons are disabled while a device is
  unreachable or its credentials don't work.
- "Update all" triggers OTA updates for all known devices, skipping those that
  are already up to date.
- Credentials and the default configuration are stored in an encrypted local file, protected by a
  master password that is only ever kept in memory.

## Packages

The [Package workflow](.github/workflows/package.yml) builds a Windows archive (portable `.exe`
plus license texts) and a Flatpak bundle, both for x86_64. They are available as artifacts of each
workflow run. Pushing a tag that matches the version in `pyproject.toml` (e.g. `v0.1.0`) also
attaches them to a draft GitHub release.

Installing the Flatpak bundle:

```sh
flatpak install --user tasmota-update-linux-x86_64.flatpak
flatpak run io.github.vaultecki.py_tasmota_update
```

The Windows executable is not code-signed, so SmartScreen may show a warning on first start.

## Running from source

Requirements:

- Python >= 3.12
- Tk, which is not a pip dependency and has to be installed as a system package on Linux, e.g.
  `pacman -S tk` on Arch.

```sh
python3.12 -m venv venv
./venv/bin/pip install --upgrade pip   # --group needs pip >= 25.1
./venv/bin/pip install -e . --group dev
./venv/bin/python -m tasmota_update
```

On first start you choose the master password used to encrypt the store file. The first network
scan starts right afterwards.

## Where data is stored

| Platform | Store file |
| --- | --- |
| Linux | `$XDG_CONFIG_HOME/py-tasmota-update/devices.enc` (default: `~/.config/...`) |
| Flatpak | `~/.var/app/io.github.vaultecki.py_tasmota_update/config/py-tasmota-update/devices.enc` |
| Windows | `%APPDATA%\py-tasmota-update\devices.enc` |

An existing store in `~/.config/py-tasmota-update/` takes precedence on Linux and Windows. The
Flatpak cannot see it; copy the file to the location above to keep using it.

## Development

```sh
./venv/bin/ruff check .
./venv/bin/mypy
./venv/bin/pytest
```

Some GUI tests (`tests/test_app_integration.py`) create real Tk widgets and are skipped if
`DISPLAY` is not set.

Building the packages locally:

```sh
# Flatpak
flatpak-builder --user --install --force-clean build-dir \
  packaging/flatpak/io.github.vaultecki.py_tasmota_update.yml

# Windows (run on Windows, output in dist/)
pip install -r packaging/requirements.txt --group package
pip install --no-deps .
pyinstaller packaging/windows/tasmota-update.spec
```

### Project structure

```
src/tasmota_update/
  scanner.py            Subnet detection + parallel network scan
  tasmota_client.py     HTTP client for the Tasmota command API
  firmware_check.py     Lookup of the latest Tasmota version (GitHub)
  crypto_store.py       Encrypted storage for credentials/default config
  models.py             Data models (Device, DeviceCredentials, DefaultConfig, ...)
  gui/                  Tkinter GUI (main window, dialogs, device row)
  assets/               Logo
packaging/              Flatpak manifest, PyInstaller spec, license collection
tests/                  Tests
```

## License

Apache License 2.0, see [LICENSE](LICENSE). The licenses of the third-party software used and
bundled are listed in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

This project is not affiliated with the Tasmota project.
