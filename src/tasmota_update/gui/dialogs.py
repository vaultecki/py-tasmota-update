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
        try:
            crypto_store.save_store(store, password, path=path)
        except OSError as exc:
            messagebox.showerror("Could not save", str(exc), parent=root)
            return None
        return store, password

    while True:
        password = simpledialog.askstring(
            "Master password", "Enter master password:", show="*", parent=root
        )
        if password is None:
            return None
        try:
            store = crypto_store.load_store(password, path=path)
        except crypto_store.StoreError as exc:
            messagebox.showerror("Error", str(exc), parent=root)
            continue
        return store, password


def _ask_new_master_password(root: tk.Tk) -> str | None:
    while True:
        password = simpledialog.askstring(
            "Set master password",
            "No existing configuration found.\nChoose a new master password:",
            show="*",
            parent=root,
        )
        if password is None:
            return None
        if not password:
            messagebox.showerror("Error", "The password must not be empty.", parent=root)
            continue
        confirm = simpledialog.askstring(
            "Confirm master password", "Repeat password:", show="*", parent=root
        )
        if confirm != password:
            messagebox.showerror("Error", "The passwords do not match.", parent=root)
            continue
        return password


def ask_new_device_ip(root: tk.Tk) -> str | None:
    while True:
        ip = simpledialog.askstring("Add device", "IP address of the plug:", parent=root)
        if ip is None:
            return None
        ip = ip.strip()
        if not is_valid_ip(ip):
            messagebox.showerror("Error", f"'{ip}' is not a valid IPv4 address.", parent=root)
            continue
        return ip


class _CredentialsDialog:
    def __init__(self, parent: tk.Tk, ip: str, current: DeviceCredentials) -> None:
        self.result: DeviceCredentials | None = None

        top = tk.Toplevel(parent)
        top.title(f"Credentials for {ip}")
        top.transient(parent)
        top.resizable(False, False)

        ttk.Label(top, text="Username:").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        user_entry = ttk.Entry(top)
        user_entry.insert(0, current.username)
        user_entry.grid(row=0, column=1, padx=6, pady=4)

        ttk.Label(top, text="Password:").grid(row=1, column=0, sticky="w", padx=6, pady=4)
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
        ttk.Button(button_frame, text="Cancel", command=on_cancel).pack(side="left", padx=4)

        user_entry.focus_set()
        top.grab_set()
        top.wait_window()


def ask_credentials(parent: tk.Tk, ip: str, current: DeviceCredentials) -> DeviceCredentials | None:
    return _CredentialsDialog(parent, ip, current).result


_DEFAULT_CONFIG_FIELDS: list[tuple[str, str, bool]] = [
    ("mqtt_host", "MQTT host", False),
    ("mqtt_port", "MQTT port", False),
    ("mqtt_user", "MQTT user", False),
    ("mqtt_password", "MQTT password", True),
    ("mqtt_topic", "MQTT topic", False),
    ("ntp_server", "NTP server", False),
    ("timezone", "Timezone", False),
]


class _DefaultConfigDialog:
    def __init__(self, parent: tk.Tk, current: DefaultConfig) -> None:
        self.result: DefaultConfig | None = None

        top = tk.Toplevel(parent)
        top.title("Default configuration")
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
        ttk.Label(top, text="Additional Backlog commands (e.g. timers):").grid(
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
        ttk.Button(button_frame, text="Cancel", command=on_cancel).pack(side="left", padx=4)

        top.grab_set()
        top.wait_window()


def ask_default_config(parent: tk.Tk, current: DefaultConfig) -> DefaultConfig | None:
    return _DefaultConfigDialog(parent, current).result
