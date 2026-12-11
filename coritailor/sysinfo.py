"""Differenze tra sistemi operativi: cartelle dei dati, Scrivania, nome del sistema."""
from __future__ import annotations

import os
import platform
import sys

IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform.startswith("win")


def app_data_dir() -> str:
    """Cartella dei dati di CoriTailor (motore IA, voci, registri)."""
    if IS_MAC:
        return os.path.expanduser("~/Library/Application Support/CoriTailor")
    if IS_WIN:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
        return os.path.join(base, "CoriTailor")
    return os.path.expanduser("~/.local/share/coritailor")


def desktop_dir() -> str:
    """La Scrivania vera (su Windows puo' essere spostata in OneDrive)."""
    try:
        from PySide6.QtCore import QStandardPaths
        d = QStandardPaths.writableLocation(QStandardPaths.DesktopLocation)
        if d and os.path.isdir(d):
            return d
    except Exception:  # noqa: BLE001
        pass
    d = os.path.expanduser("~/Desktop")
    return d if os.path.isdir(d) else os.path.expanduser("~")


def system_name() -> str:
    if IS_MAC:
        return f"macOS {platform.mac_ver()[0]}"
    if IS_WIN:
        return f"Windows {platform.release()} ({platform.version()})"
    return platform.platform()


def exe_name(name: str) -> str:
    return name + ".exe" if IS_WIN else name


def no_window_flags() -> int:
    """Su Windows evita che ogni comando del motore IA apra una finestra nera."""
    if IS_WIN:
        import subprocess
        return getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return 0
