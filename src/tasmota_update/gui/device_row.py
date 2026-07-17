"""Widget row representing a single device: status dot, name, action buttons."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from tasmota_update.gui.logic import (
    auth_gated_button_state,
    device_display_name,
    firmware_display,
    status_color,
    status_label,
    update_button_state,
)
from tasmota_update.models import Device


class DeviceRow(ttk.Frame):
    """One row in the device list: reachability dot + IP/name + per-device buttons."""

    def __init__(
        self,
        parent: tk.Widget,
        device: Device,
        on_update: Callable[[str], None],
        on_apply_config: Callable[[str], None],
        on_edit_credentials: Callable[[str], None],
        on_remove: Callable[[str], None],
        latest_version: str | None = None,
    ) -> None:
        super().__init__(parent, padding=4, relief="groove")
        self.ip = device.ip
        self._latest_version = latest_version

        self.indicator = tk.Canvas(self, width=14, height=14, highlightthickness=0)
        self.indicator.grid(row=0, column=0, padx=(0, 6))
        self._dot = self.indicator.create_oval(2, 2, 12, 12, fill="#9e9e9e", outline="")

        self.name_var = tk.StringVar()
        ttk.Label(self, textvariable=self.name_var, width=32, anchor="w").grid(
            row=0, column=1, sticky="w"
        )

        self.status_var = tk.StringVar()
        ttk.Label(self, textvariable=self.status_var, width=16, anchor="w").grid(
            row=0, column=2, sticky="w"
        )

        self.firmware_var = tk.StringVar()
        ttk.Label(self, textvariable=self.firmware_var, width=20, anchor="w").grid(
            row=0, column=3, sticky="w"
        )

        self.update_button = ttk.Button(
            self, text="Update", command=lambda: on_update(self.ip)
        )
        self.update_button.grid(row=0, column=4, padx=2)
        self.config_button = ttk.Button(
            self, text="Standardkonfig", command=lambda: on_apply_config(self.ip)
        )
        self.config_button.grid(row=0, column=5, padx=2)
        ttk.Button(self, text="Zugangsdaten", command=lambda: on_edit_credentials(self.ip)).grid(
            row=0, column=6, padx=2
        )
        ttk.Button(self, text="Entfernen", command=lambda: on_remove(self.ip)).grid(
            row=0, column=7, padx=2
        )

        self.update_device(device)

    def update_device(self, device: Device) -> None:
        self._device = device
        self.name_var.set(device_display_name(device.ip, device.module_name))
        self.status_var.set(status_label(device.status))
        self.indicator.itemconfig(self._dot, fill=status_color(device.status))
        self.firmware_var.set(
            firmware_display(device.status, device.needs_auth, device.firmware_version)
        )
        self.update_button.configure(
            state=update_button_state(
                device.status, device.needs_auth, device.firmware_version, self._latest_version
            )
        )
        self.config_button.configure(
            state=auth_gated_button_state(device.status, device.needs_auth)
        )

    def set_latest_version(self, latest_version: str | None) -> None:
        self._latest_version = latest_version
        self.update_device(self._device)
