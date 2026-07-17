"""Modal Tkinter dialogs: master password prompt, add device, credentials, default config."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

from tasmota_update import crypto_store
from tasmota_update.gui.logic import is_valid_ip
from tasmota_update.models import DefaultConfig, DeviceCredentials, StoreData


def prompt_master_password_and_load(
    root: tk.Tk, path: Path = crypto_store.DEFAULT_STORE_PATH
) -> tuple[StoreData, str] | None:
    """Ask for the master password, creating a new store on first run.

    Returns ``None`` if the user cancels.
    """
    if not crypto_store.store_exists(path):
        password = _ask_new_master_password(root)
        if password is None:
            return None
        store = crypto_store.create_empty_store()
        crypto_store.save_store(store, password, path=path)
        return store, password

    while True:
        password = simpledialog.askstring(
            "Master-Passwort", "Master-Passwort eingeben:", show="*", parent=root
        )
        if password is None:
            return None
        try:
            store = crypto_store.load_store(password, path=path)
        except crypto_store.StoreError as exc:
            messagebox.showerror("Fehler", str(exc), parent=root)
            continue
        return store, password


def _ask_new_master_password(root: tk.Tk) -> str | None:
    while True:
        password = simpledialog.askstring(
            "Master-Passwort festlegen",
            "Es wurde noch keine Config gefunden.\nNeues Master-Passwort festlegen:",
            show="*",
            parent=root,
        )
        if password is None:
            return None
        if not password:
            messagebox.showerror("Fehler", "Passwort darf nicht leer sein.", parent=root)
            continue
        confirm = simpledialog.askstring(
            "Master-Passwort bestätigen", "Passwort wiederholen:", show="*", parent=root
        )
        if confirm != password:
            messagebox.showerror("Fehler", "Passwörter stimmen nicht überein.", parent=root)
            continue
        return password


def ask_new_device_ip(root: tk.Tk) -> str | None:
    while True:
        ip = simpledialog.askstring("Gerät hinzufügen", "IP-Adresse der Steckdose:", parent=root)
        if ip is None:
            return None
        ip = ip.strip()
        if not is_valid_ip(ip):
            messagebox.showerror("Fehler", f"'{ip}' ist keine gültige IP-Adresse.", parent=root)
            continue
        return ip


class _CredentialsDialog:
    def __init__(self, parent: tk.Tk, ip: str, current: DeviceCredentials) -> None:
        self.result: DeviceCredentials | None = None

        top = tk.Toplevel(parent)
        top.title(f"Zugangsdaten für {ip}")
        top.transient(parent)
        top.resizable(False, False)

        ttk.Label(top, text="Benutzername:").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        user_entry = ttk.Entry(top)
        user_entry.insert(0, current.username)
        user_entry.grid(row=0, column=1, padx=6, pady=4)

        ttk.Label(top, text="Passwort:").grid(row=1, column=0, sticky="w", padx=6, pady=4)
        password_entry = ttk.Entry(top, show="*")
        password_entry.insert(0, current.password)
        password_entry.grid(row=1, column=1, padx=6, pady=4)

        def on_ok() -> None:
            self.result = DeviceCredentials(
                username=user_entry.get().strip(), password=password_entry.get()
            )
            top.destroy()

        def on_cancel() -> None:
            top.destroy()

        button_frame = ttk.Frame(top)
        button_frame.grid(row=2, column=0, columnspan=2, pady=6)
        ttk.Button(button_frame, text="OK", command=on_ok).pack(side="left", padx=4)
        ttk.Button(button_frame, text="Abbrechen", command=on_cancel).pack(side="left", padx=4)

        user_entry.focus_set()
        top.grab_set()
        top.wait_window()


def ask_credentials(parent: tk.Tk, ip: str, current: DeviceCredentials) -> DeviceCredentials | None:
    return _CredentialsDialog(parent, ip, current).result


_DEFAULT_CONFIG_FIELDS: list[tuple[str, str, bool]] = [
    ("mqtt_host", "MQTT Host", False),
    ("mqtt_port", "MQTT Port", False),
    ("mqtt_user", "MQTT User", False),
    ("mqtt_password", "MQTT Passwort", True),
    ("mqtt_topic", "MQTT Topic", False),
    ("ntp_server", "NTP Server", False),
    ("timezone", "Timezone", False),
]


class _DefaultConfigDialog:
    def __init__(self, parent: tk.Tk, current: DefaultConfig) -> None:
        self.result: DefaultConfig | None = None

        top = tk.Toplevel(parent)
        top.title("Standardkonfiguration")
        top.transient(parent)
        top.resizable(False, False)

        entries: dict[str, ttk.Entry] = {}
        for row, (field_name, label, is_secret) in enumerate(_DEFAULT_CONFIG_FIELDS):
            ttk.Label(top, text=f"{label}:").grid(row=row, column=0, sticky="w", padx=6, pady=3)
            entry = ttk.Entry(top, show="*" if is_secret else "")
            entry.insert(0, getattr(current, field_name))
            entry.grid(row=row, column=1, sticky="we", padx=6, pady=3)
            entries[field_name] = entry

        extra_row = len(_DEFAULT_CONFIG_FIELDS)
        ttk.Label(top, text="Weitere Backlog-Kommandos (z.B. Timer):").grid(
            row=extra_row, column=0, columnspan=2, sticky="w", padx=6, pady=(8, 0)
        )
        extra_text = tk.Text(top, width=42, height=4)
        extra_text.insert("1.0", current.extra_backlog)
        extra_text.grid(row=extra_row + 1, column=0, columnspan=2, padx=6, pady=(0, 6))

        def on_ok() -> None:
            self.result = DefaultConfig(
                mqtt_host=entries["mqtt_host"].get().strip(),
                mqtt_port=entries["mqtt_port"].get().strip(),
                mqtt_user=entries["mqtt_user"].get().strip(),
                mqtt_password=entries["mqtt_password"].get().strip(),
                mqtt_topic=entries["mqtt_topic"].get().strip(),
                ntp_server=entries["ntp_server"].get().strip(),
                timezone=entries["timezone"].get().strip(),
                extra_backlog=extra_text.get("1.0", "end").strip(),
            )
            top.destroy()

        def on_cancel() -> None:
            top.destroy()

        button_frame = ttk.Frame(top)
        button_frame.grid(row=extra_row + 2, column=0, columnspan=2, pady=6)
        ttk.Button(button_frame, text="OK", command=on_ok).pack(side="left", padx=4)
        ttk.Button(button_frame, text="Abbrechen", command=on_cancel).pack(side="left", padx=4)

        top.grab_set()
        top.wait_window()


def ask_default_config(parent: tk.Tk, current: DefaultConfig) -> DefaultConfig | None:
    return _DefaultConfigDialog(parent, current).result
