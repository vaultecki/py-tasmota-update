"""Entry point: ``python -m tasmota_update`` / the ``tasmota-update`` console script."""

from __future__ import annotations

import argparse
import tkinter as tk
from importlib import resources
from importlib.metadata import version

from tasmota_update.gui import dialogs
from tasmota_update.gui.app import TasmotaApp


def main() -> None:
    parser = argparse.ArgumentParser(prog="tasmota-update")
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version('tasmota-update')}"
    )
    parser.parse_args()

    # The class name lets Linux desktops match the window to its .desktop file.
    root = tk.Tk(className="tasmota-update")
    icon = resources.files("tasmota_update") / "assets" / "icon.png"
    root.iconphoto(True, tk.PhotoImage(master=root, data=icon.read_bytes()))
    root.withdraw()

    loaded = dialogs.prompt_master_password_and_load(root)
    if loaded is None:
        root.destroy()
        return
    store_data, master_password = loaded

    root.deiconify()
    TasmotaApp(root, store_data, master_password)
    root.mainloop()


if __name__ == "__main__":
    main()
