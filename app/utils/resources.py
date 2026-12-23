"""Resolución de rutas de recursos compatible con ejecución directa y PyInstaller."""

from __future__ import annotations

import sys
from pathlib import Path


def _base_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent.parent


def get_resource_path(relative_path: str) -> Path:
    """Devuelve la ruta absoluta de un recurso incluido en el paquete."""
    return _base_dir() / relative_path


def get_app_icon_path() -> Path:
    """Devuelve el icono principal adecuado para el sistema operativo."""
    if sys.platform == "win32":
        ico = get_resource_path("assets/icons/localpdf.ico")
        if ico.exists():
            return ico
    return get_resource_path("assets/icons/localpdf.png")
