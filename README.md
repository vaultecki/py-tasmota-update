# tasmota-update

Scannt das lokale Netzwerk nach Tasmota-WiFi-Steckdosen, zeigt ihre Erreichbarkeit in einer
Tkinter-Oberfläche an und kann OTA-Updates sowie eine Standardkonfiguration (MQTT, NTP,
Timezone, Timer, ...) einzeln oder für alle Geräte auslösen. IP/User/Passwort-Kombos werden
verschlüsselt (Argon2id-Keyderivation + PyNaCl `SecretBox`) in `~/.config/py-tasmota-update/devices.enc`
gespeichert.

## Voraussetzungen

- Python >= 3.11
- Tk muss als Systempaket installiert sein, damit `import tkinter` funktioniert (ist keine
  pip-Abhängigkeit), z.B. auf Arch: `pacman -S tk`.

## Setup

```sh
python -m venv venv
./venv/bin/pip install -e . --group dev
```

## Starten

```sh
./venv/bin/python -m tasmota_update
```

Beim ersten Start wird ein Master-Passwort festgelegt, mit dem die Config-Datei verschlüsselt wird.

## Qualitätssicherung

```sh
./venv/bin/ruff check .
./venv/bin/mypy
./venv/bin/pytest
```
