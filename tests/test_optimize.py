"""Pruebas para Comprimir PDF (niveles, avanzado, lote) y Reparar PDF."""

from __future__ import annotations

from pathlib import Path

import fitz
import pytest

from app.core.exceptions import EncryptedPDFError, InvalidFileError
from app.core.optimize import compress_pdf, compress_pdfs_batch, repair_pdf


def test_compress_pdf_levels_reduce_size(heavy_image_pdf: Path, tmp_path: Path) -> None:
    orig_size = heavy_image_pdf.stat().st_size
    results = {}
    for level in ("low", "recommended", "extreme"):
        out = tmp_path / f"comp_{level}.pdf"
        res = compress_pdf(heavy_image_pdf, out, level=level)
        assert out.exists()
        assert res.output_bytes < orig_size
        results[level] = res.output_bytes

    assert results["extreme"] <= results["recommended"] <= results["low"]


def test_compress_pdf_advanced_grayscale_and_batch(
    heavy_image_pdf: Path, multipage_pdf: Path, tmp_path: Path
) -> None:
    out_gray = tmp_path / "gray.pdf"
    res = compress_pdf(
        heavy_image_pdf,
        out_gray,
        max_dpi=90,
        jpeg_quality=45,
        grayscale=True,
        garbage=4,
        deflate=True,
    )
    assert res.output_bytes < heavy_image_pdf.stat().st_size

    batch_res = compress_pdfs_batch([heavy_image_pdf, multipage_pdf], tmp_path / "batch", level="recommended")
    assert len(batch_res.output_paths) == 2
    for p in batch_res.output_paths:
        assert p.exists()


def test_repair_pdf_recovers_damaged(damaged_pdf: Path, tmp_path: Path) -> None:
    out = tmp_path / "reparado.pdf"
    res = repair_pdf(damaged_pdf, out)
    assert out.exists()
    assert res.details["leading_bytes_stripped"] > 0
    doc = fitz.open(str(out))
    try:
        assert doc.page_count == 3
        assert "SEGUNDO_DOC_1" in doc[0].get_text()
    finally:
        doc.close()


def test_repair_pdf_errors(encrypted_pdf: Path, garbage_file: Path, tmp_path: Path) -> None:
    with pytest.raises(EncryptedPDFError):
        repair_pdf(encrypted_pdf, tmp_path / "rep_enc.pdf")
    with pytest.raises(InvalidFileError):
        repair_pdf(garbage_file, tmp_path / "rep_garb.pdf")
