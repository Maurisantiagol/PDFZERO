"""Tipos de datos y contratos comunes para el motor app/core."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

ProgressCallback = Callable[[int, str], None]
CancelCheck = Callable[[], bool]


def report_progress(cb: ProgressCallback | None, percent: int, message: str) -> None:
    """Emite progreso acotado entre 0 y 100 si hay callback configurado."""
    if cb is not None:
        clamped = max(0, min(100, int(percent)))
        cb(clamped, message)


def check_cancelled(cancel_check: CancelCheck | None) -> None:
    """Lanza OperationCancelledError si el usuario solicitó cancelar."""
    from .exceptions import OperationCancelledError

    if cancel_check is not None and cancel_check():
        raise OperationCancelledError("Operación cancelada por el usuario.")


@dataclass(slots=True)
class ToolResult:
    """Resultado estandarizado de cualquier operación PDF o de imágenes."""

    output_paths: list[Path]
    output_dir: Path
    input_bytes: int
    output_bytes: int
    summary: str
    details: dict[str, Any] = field(default_factory=dict)

    @property
    def bytes_saved(self) -> int:
        return self.input_bytes - self.output_bytes

    @property
    def reduction_percent(self) -> float:
        if self.input_bytes <= 0:
            return 0.0
        return ((self.input_bytes - self.output_bytes) / self.input_bytes) * 100.0


@dataclass(slots=True)
class MergeInput:
    """Entrada individual para la herramienta Unir PDF."""

    path: Path
    page_range: str | None = None
    bookmark_title: str | None = None


@dataclass(slots=True)
class PageOperation:
    """Operación por página para la herramienta Organizar páginas."""

    page_index: int
    rotation: int = 0  # 0, 90, 180 o 270 grados en sentido horario


@dataclass(slots=True)
class PDFMetadata:
    """Resumen legible de metadatos estándar y XMP de un PDF."""

    title: str
    author: str
    subject: str
    keywords: str
    creator: str
    producer: str
    creation_date: str
    mod_date: str
    has_xmp: bool
    xmp_length: int
    raw_dict: dict[str, str] = field(default_factory=dict)

    @property
    def is_empty(self) -> bool:
        standard_values = [
            self.title,
            self.author,
            self.subject,
            self.keywords,
            self.creator,
            self.producer,
            self.creation_date,
            self.mod_date,
        ]
        return not any(v.strip() for v in standard_values) and not self.has_xmp
