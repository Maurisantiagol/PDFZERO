"""Renderizado rápido de miniaturas PNG con PyMuPDF."""

from __future__ import annotations

from pathlib import Path

import fitz

from app.utils.validators import validate_pdf

from .exceptions import PageRangeError
from .types import CancelCheck, ProgressCallback, check_cancelled, report_progress


def render_page_png(pdf_path: Path, page_index: int, max_width: int = 180) -> bytes:
    """Renderiza una sola página como bytes PNG respetando su proporción."""
    info = validate_pdf(pdf_path)
    if page_index < 0 or page_index >= info.page_count:
        raise PageRangeError(
            f"Índice de página inválido ({page_index + 1}) para un documento de {info.page_count} páginas."
        )

    doc = fitz.open(str(pdf_path))
    try:
        page = doc.load_page(page_index)
        width = max(1.0, float(page.rect.width))
        scale = max(0.05, float(max_width) / width)
        matrix = fitz.Matrix(scale, scale)
        pix = page.get_pixmap(matrix=matrix, alpha=False)
        return pix.tobytes("png")
    finally:
        doc.close()


def render_all_thumbnails(
    pdf_path: Path,
    max_width: int = 160,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> list[bytes]:
    """Renderiza miniaturas PNG de todas las páginas de un PDF."""
    validate_pdf(pdf_path)
    doc = fitz.open(str(pdf_path))
    thumbnails: list[bytes] = []
    try:
        total = doc.page_count
        for idx in range(total):
            check_cancelled(cancel_check)
            page = doc.load_page(idx)
            width = max(1.0, float(page.rect.width))
            scale = max(0.05, float(max_width) / width)
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
            thumbnails.append(pix.tobytes("png"))
            report_progress(
                progress_cb,
                int(((idx + 1) / max(1, total)) * 100),
                f"Generando miniatura {idx + 1} de {total}...",
            )
        return thumbnails
    finally:
        doc.close()
