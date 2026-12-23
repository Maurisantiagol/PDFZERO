"""Operaciones seguras de rutas, escritura atómica y apertura de carpetas."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


def ensure_unique_path(path: Path) -> Path:
    """Evita sobrescribir archivos existentes añadiendo sufijos numéricos (_2, _3, ...)."""
    candidate = Path(path)
    if not candidate.exists():
        return candidate

    parent = candidate.parent
    stem = candidate.stem
    suffix = candidate.suffix
    counter = 2
    while True:
        alt = parent / f"{stem}_{counter}{suffix}"
        if not alt.exists():
            return alt
        counter += 1


def build_output_path(
    input_path: Path,
    suffix: str,
    output_dir: Path | None = None,
    extension: str | None = None,
) -> Path:
    """Construye una ruta de salida única basada en el archivo original."""
    src = Path(input_path)
    target_dir = Path(output_dir) if output_dir is not None else src.parent
    ext = extension if extension is not None else src.suffix
    if ext and not ext.startswith("."):
        ext = f".{ext}"
    return ensure_unique_path(target_dir / f"{src.stem}{suffix}{ext}")


@contextmanager
def atomic_output_path(target_path: Path, temp_dir: Path) -> Iterator[Path]:
    """Escribe en un temporal y solo mueve al destino cuando finaliza sin errores."""
    final_path = Path(target_path)
    tmp_root = Path(temp_dir)
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp_file = tmp_root / f".tmp_{uuid.uuid4().hex}{final_path.suffix}"
    try:
        yield tmp_file
        if not tmp_file.exists():
            raise FileNotFoundError(f"No se generó el archivo temporal esperado: {tmp_file}")
        final_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(tmp_file), str(final_path))
    except Exception:
        if tmp_file.exists():
            try:
                tmp_file.unlink()
            except OSError:
                pass
        raise


def format_bytes(size: int) -> str:
    """Formatea un tamaño en bytes de forma legible."""
    value = float(max(0, size))
    if value < 1024:
        return f"{int(value)} B"
    for unit in ("KB", "MB", "GB", "TB"):
        value /= 1024.0
        if value < 1024.0 or unit == "TB":
            return f"{value:.2f} {unit}".replace(".", ",")
    return f"{value:.2f} TB".replace(".", ",")


def open_in_file_manager(path: Path) -> bool:
    """Abre el explorador de archivos en la carpeta (o seleccionando el archivo)."""
    target = Path(path)
    if not target.exists():
        target = target.parent
    if not target.exists():
        return False

    try:
        if sys.platform == "win32":
            if target.is_file():
                subprocess.Popen(["explorer", f"/select,{target}"])
            else:
                os.startfile(str(target))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            if target.is_file():
                subprocess.Popen(["open", "-R", str(target)])
            else:
                subprocess.Popen(["open", str(target)])
        else:
            folder = target if target.is_dir() else target.parent
            subprocess.Popen(["xdg-open", str(folder)])
        return True
    except OSError:
        return False
