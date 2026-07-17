"""Entry point: ``python -m tasmota_update`` / the ``tasmota-update`` console script."""

from __future__ import annotations

import tkinter as tk

from tasmota_update.gui import dialogs
from tasmota_update.gui.app import TasmotaApp


def main() -> None:
    root = tk.Tk()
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
