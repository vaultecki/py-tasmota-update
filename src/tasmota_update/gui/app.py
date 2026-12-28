"""Main Tkinter application window."""

from __future__ import annotations

import ipaddress
import queue
import threading
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any

from tasmota_update import crypto_store, firmware_check, scanner, tasmota_client
from tasmota_update.gui import dialogs
from tasmota_update.gui.device_row import DeviceRow
from tasmota_update.models import Device, DeviceCredentials, DeviceStatus, StoreData, TasmotaResult

_POLL_INTERVAL_MS = 100


@dataclass(slots=True)
class _Event:
    kind: str
    payload: Any = None


class TasmotaApp:
    """Wires together scanner/client/crypto_store with the Tkinter widgets."""

    def __init__(
        self,
        root: tk.Tk,
        store_data: StoreData,
        master_password: str,
        store_path: Path = crypto_store.DEFAULT_STORE_PATH,
    ) -> None:
        self.root = root
        self.store_path = store_path
        self.master_password = master_password
        self.credentials: dict[str, DeviceCredentials] = dict(store_data.devices)
        self.default_config = store_data.default_config
        self.devices: dict[str, Device] = {}
        self.rows: dict[str, DeviceRow] = {}
        self.latest_firmware_version: str | None = None
        self._scan_running = False
        self._queue: queue.Queue[_Event] = queue.Queue()

        root.title("Tasmota Update")
        root.geometry("820x480")
        root.minsize(600, 300)

        self._build_toolbar()
        self._build_list()

        self._status_var = tk.StringVar(value="Ready.")
        ttk.Label(root, textvariable=self._status_var, anchor="w").pack(
            fill="x", padx=6, pady=(0, 4)
        )

        for ip in list(self.credentials):
            self._ensure_device(ip)

        self.root.after(_POLL_INTERVAL_MS, self._poll_queue)
        self._on_scan()
        threading.Thread(target=self._check_latest_version_worker, daemon=True).start()

    # -- UI construction ---------------------------------------------------

    def _build_toolbar(self) -> None:
        toolbar = ttk.Frame(self.root, padding=6)
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Scan network", command=self._on_scan).pack(
            side="left", padx=2
        )
        ttk.Button(toolbar, text="Add device", command=self._on_add_device).pack(
            side="left", padx=2
        )
        ttk.Button(toolbar, text="Update all", command=self._on_update_all).pack(
            side="left", padx=2
        )
        ttk.Button(
            toolbar, text="Edit default config", command=self._on_edit_default_config
        ).pack(side="left", padx=2)

    def _build_list(self) -> None:
        container = ttk.Frame(self.root)
        container.pack(fill="both", expand=True, padx=6, pady=6)

        canvas = tk.Canvas(container, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        self._list_frame = ttk.Frame(canvas)

        self._list_frame.bind(
            "<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=self._list_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    # -- device bookkeeping --------------------------------------------------

    def _ensure_device(self, ip: str) -> Device:
        if ip not in self.devices:
            device = Device(ip=ip)
            self.devices[ip] = device
            row = DeviceRow(
                self._list_frame,
                device,
                on_update=self._on_update_one,
                on_apply_config=self._on_apply_config_one,
                on_edit_credentials=self._on_edit_credentials,
                on_remove=self._on_remove_device,
                latest_version=self.latest_firmware_version,
            )
            row.pack(fill="x", pady=1)
            self.rows[ip] = row
            self._resort_rows()
        return self.devices[ip]

    def _resort_rows(self) -> None:
        def sort_key(ip: str) -> tuple[int, int]:
            # Stores written by older versions may contain IPv6 addresses,
            # which cannot be compared to IPv4 ones directly.
            address = ipaddress.ip_address(ip)
            return address.version, int(address)

        for ip in sorted(self.rows, key=sort_key):
            self.rows[ip].pack_forget()
            self.rows[ip].pack(fill="x", pady=1)

    def _update_device_row(self, device: Device) -> None:
        # _ensure_device only creates the row if the ip is unknown, so it
        # must run before self.devices is overwritten below.
        self._ensure_device(device.ip)
        self.devices[device.ip] = device
        self.rows[device.ip].update_device(device)

    # -- toolbar actions ------------------------------------------------

    def _on_scan(self) -> None:
        if self._scan_running:
            return
        self._scan_running = True
        self._status_var.set("Scanning network ...")
        threading.Thread(
            target=self._scan_worker, args=(list(self.devices),), daemon=True
        ).start()

    def _scan_worker(self, known_ips: list[str]) -> None:
        def report(device: Device) -> None:
            self._queue.put(_Event("scan_progress", device))

        try:
            hosts = scanner.subnet_hosts(scanner.detect_local_ip())
            # Known devices may live outside the local subnet.
            scanner.scan_network(
                dict.fromkeys([*hosts, *known_ips]),
                credentials_lookup=self.credentials.get,
                on_result=report,
            )
        finally:
            self._queue.put(_Event("scan_done"))

    def _check_latest_version_worker(self) -> None:
        version = firmware_check.fetch_latest_version()
        self._queue.put(_Event("latest_version", version))

    def _on_add_device(self) -> None:
        ip = dialogs.ask_new_device_ip(self.root)
        if ip is None:
            return
        self.credentials.setdefault(ip, DeviceCredentials())
        self._ensure_device(ip)
        self._save_store()
        self._refresh_one(ip)

    def _on_update_all(self) -> None:
        ips = list(self.devices.keys())
        if not ips:
            messagebox.showinfo("Update all", "No known devices.", parent=self.root)
            return
        if not messagebox.askyesno(
            "Update all",
            f"Trigger an OTA update for {len(ips)} device(s)?",
            parent=self.root,
        ):
            return
        self._status_var.set(f"Updating {len(ips)} device(s) ...")
        threading.Thread(target=self._update_all_worker, args=(ips,), daemon=True).start()

    def _update_all_worker(self, ips: list[str]) -> None:
        failed = 0
        for ip in ips:
            result = self._trigger_upgrade_if_needed(ip)
            failed += not result.success
            self._queue.put(_Event("update_result", (ip, result)))
        self._queue.put(_Event("bulk_update_done", failed))

    def _trigger_upgrade_if_needed(self, ip: str) -> TasmotaResult:
        """Skip the OTA trigger if we can positively confirm the device is already current."""
        device = self.devices.get(ip)
        if device is not None and not self._device_needs_update(device):
            return TasmotaResult(success=True, message="Already up to date, skipped")
        return tasmota_client.trigger_upgrade(ip, self.credentials.get(ip))

    def _device_needs_update(self, device: Device) -> bool:
        if not self.latest_firmware_version or not device.firmware_version:
            return True
        return firmware_check.is_update_available(
            device.firmware_version, self.latest_firmware_version
        )

    def _on_edit_default_config(self) -> None:
        new_config = dialogs.ask_default_config(self.root, self.default_config)
        if new_config is None:
            return
        self.default_config = new_config
        self._save_store()

    # -- per-row actions --------------------------------------------------

    def _on_update_one(self, ip: str) -> None:
        self._status_var.set(f"Updating {ip} ...")
        threading.Thread(target=self._update_one_worker, args=(ip,), daemon=True).start()

    def _update_one_worker(self, ip: str) -> None:
        self._queue.put(_Event("update_result", (ip, self._trigger_upgrade_if_needed(ip))))

    def _on_apply_config_one(self, ip: str) -> None:
        self._status_var.set(f"Sending default config to {ip} ...")
        threading.Thread(target=self._apply_config_worker, args=(ip,), daemon=True).start()

    def _apply_config_worker(self, ip: str) -> None:
        result = tasmota_client.apply_default_config(
            ip, self.default_config, self.credentials.get(ip)
        )
        self._queue.put(_Event("config_result", (ip, result)))

    def _on_edit_credentials(self, ip: str) -> None:
        current = self.credentials.get(ip, DeviceCredentials())
        new_creds = dialogs.ask_credentials(self.root, ip, current)
        if new_creds is None:
            return
        self.credentials[ip] = new_creds
        self._save_store()
        self._status_var.set(f"Checking {ip} with new credentials ...")
        self._refresh_one(ip)

    def _on_remove_device(self, ip: str) -> None:
        if not messagebox.askyesno(
            "Remove", f"Remove {ip} from the list?", parent=self.root
        ):
            return
        self.devices.pop(ip, None)
        self.credentials.pop(ip, None)
        row = self.rows.pop(ip, None)
        if row is not None:
            row.destroy()
        self._save_store()

    def _refresh_one(self, ip: str) -> None:
        threading.Thread(target=self._refresh_one_worker, args=(ip,), daemon=True).start()

    def _refresh_one_worker(self, ip: str) -> None:
        device = tasmota_client.fetch_device(ip, self.credentials.get(ip))
        self._queue.put(_Event("scan_progress", device))

    # -- persistence ----------------------------------------------------

    def _save_store(self) -> None:
        store = StoreData(devices=dict(self.credentials), default_config=self.default_config)
        try:
            crypto_store.save_store(store, self.master_password, path=self.store_path)
        except OSError as exc:
            messagebox.showerror("Could not save", str(exc), parent=self.root)

    # -- background event loop ----------------------------------------

    def _poll_queue(self) -> None:
        try:
            while True:
                event = self._queue.get_nowait()
                self._handle_event(event)
        except queue.Empty:
            pass
        self.root.after(_POLL_INTERVAL_MS, self._poll_queue)

    def _handle_event(self, event: _Event) -> None:
        if event.kind == "scan_progress":
            device: Device = event.payload
            # Only reachable devices get a new row. Known ones are updated
            # even if they didn't answer, so that a device that went offline
            # doesn't keep showing its previous state.
            if device.status == DeviceStatus.ONLINE or device.ip in self.devices:
                self._update_device_row(device)
        elif event.kind == "scan_done":
            self._scan_running = False
            self._status_var.set("Scan finished.")
        elif event.kind in ("update_result", "config_result"):
            ip, result = event.payload
            self._on_result(ip, result)
        elif event.kind == "bulk_update_done":
            failed: int = event.payload
            self._status_var.set(
                f"Updates triggered, {failed} failed."
                if failed
                else "All updates triggered."
            )
        elif event.kind == "latest_version":
            self._on_latest_version(event.payload)

    def _on_latest_version(self, version: str | None) -> None:
        self.latest_firmware_version = version
        for row in self.rows.values():
            row.set_latest_version(version)
        if version:
            self._status_var.set(f"Latest Tasmota version on GitHub: {version}")
        else:
            self._status_var.set(
                "Could not determine the latest Tasmota version (offline?)."
            )

    def _on_result(self, ip: str, result: TasmotaResult) -> None:
        prefix = "OK" if result.success else "Error"
        self._status_var.set(f"{ip}: {prefix} - {result.message}")
