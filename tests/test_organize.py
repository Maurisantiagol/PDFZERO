"""Pruebas para Unir, Dividir y Organizar páginas."""

from __future__ import annotations

from pathlib import Path

import fitz

from app.core.organize import merge_pdfs, organize_pdf, split_pdf
from app.core.types import MergeInput, PageOperation


def test_merge_pdfs_with_bookmarks_and_ranges(multipage_pdf: Path, second_pdf: Path, tmp_path: Path) -> None:
    out = tmp_path / "unido.pdf"
    res = merge_pdfs(
        [
            MergeInput(path=multipage_pdf, page_range="1-2", bookmark_title="Primero"),
            MergeInput(path=second_pdf, page_range="2-3", bookmark_title="Segundo"),
        ],
        out,
        add_bookmarks=True,
    )
    assert res.output_paths == [out]
    doc = fitz.open(str(out))
    try:
        assert doc.page_count == 4
        assert "PAGINA_MARCADOR_1" in doc[0].get_text()
        assert "PAGINA_MARCADOR_2" in doc[1].get_text()
        assert "SEGUNDO_DOC_2" in doc[2].get_text()
        assert "SEGUNDO_DOC_3" in doc[3].get_text()
        toc = doc.get_toc()
        assert toc == [[1, "Primero", 1], [1, "Segundo", 3]]
    finally:
        doc.close()


def test_split_pdf_all_modes(multipage_pdf: Path, tmp_path: Path) -> None:
    # Rango simple
    r1 = split_pdf(multipage_pdf, tmp_path / "m_range", mode="range", page_range="2-4", prefix="doc")
    assert len(r1.output_paths) == 1
    assert r1.output_paths[0].name.startswith("doc_")
    with fitz.open(str(r1.output_paths[0])) as d:
        assert d.page_count == 3

    # Individuales
    r2 = split_pdf(multipage_pdf, tmp_path / "m_ind", mode="individual")
    assert len(r2.output_paths) == 6

    # Cada N páginas
    r3 = split_pdf(multipage_pdf, tmp_path / "m_every", mode="every_n", every_n=2, prefix="blk")
    assert len(r3.output_paths) == 3
    for p in r3.output_paths:
        assert p.name.startswith("blk_")
        with fitz.open(str(p)) as d:
            assert d.page_count == 2

    # Múltiples rangos
    r4 = split_pdf(multipage_pdf, tmp_path / "m_multi", mode="multi_ranges", multi_ranges="1-2; 5-6")
    assert len(r4.output_paths) == 2
    with fitz.open(str(r4.output_paths[1])) as d:
        assert "PAGINA_MARCADOR_5" in d[0].get_text()


def test_organize_pdf_reorder_rotate_delete_extract(multipage_pdf: Path, tmp_path: Path) -> None:
    out = tmp_path / "organizado.pdf"
    ops = [
        PageOperation(page_index=2, rotation=90),
        PageOperation(page_index=0, rotation=180),
        PageOperation(page_index=5, rotation=270),
    ]
    res = organize_pdf(multipage_pdf, out, ops)
    assert res.output_paths == [out]
    doc = fitz.open(str(out))
    try:
        assert doc.page_count == 3
        assert "PAGINA_MARCADOR_3" in doc[0].get_text()
        assert doc[0].rotation == 90
        assert "PAGINA_MARCADOR_1" in doc[1].get_text()
        assert doc[1].rotation == 180
        assert "PAGINA_MARCADOR_6" in doc[2].get_text()
        assert doc[2].rotation == 270
    finally:
        doc.close()
