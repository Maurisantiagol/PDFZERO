"""Pruebas para Marca de agua (texto/imagen) y Numeración de páginas."""

from __future__ import annotations

from pathlib import Path

import fitz

from app.core.edit import add_page_numbers, add_watermark


def test_text_watermark_range_and_layer(multipage_pdf: Path, tmp_path: Path) -> None:
    out = tmp_path / "wm_text.pdf"
    res = add_watermark(
        multipage_pdf,
        out,
        mode="text",
        text="CONFIDENCIAL",
        position="diagonal",
        opacity=0.25,
        angle=35,
        font_size=42,
        color_hex="#DC2626",
        overlay=False,
        page_range="2-3",
    )
    assert res.details["pages_watermarked"] == 2
    with fitz.open(str(out)) as doc:
        assert "CONFIDENCIAL" not in doc[0].get_text()
        assert "CONFIDENCIAL" in doc[1].get_text()
        assert "CONFIDENCIAL" in doc[2].get_text()
        assert "CONFIDENCIAL" not in doc[3].get_text()


def test_image_watermark(second_pdf: Path, sample_images: dict[str, Path], tmp_path: Path) -> None:
    out = tmp_path / "wm_img.pdf"
    res = add_watermark(
        second_pdf,
        out,
        mode="image",
        image_path=sample_images["png"],
        position="bottom_right",
        opacity=0.4,
        angle=15,
        image_scale=0.25,
    )
    assert res.details["pages_watermarked"] == 3
    with fitz.open(str(out)) as doc:
        assert len(doc[0].get_images()) >= 1


def test_page_numbers_skip_cover_and_start(multipage_pdf: Path, tmp_path: Path) -> None:
    out = tmp_path / "numerado.pdf"
    res = add_page_numbers(
        multipage_pdf,
        out,
        format_style="slash",
        vertical_pos="bottom",
        horizontal_pos="center",
        start_number=10,
        skip_first_page=True,
        margin_x=32,
        margin_y=20,
        font_name="helv",
        font_size=10,
        color_hex="#1F2937",
    )
    assert res.details["pages_numbered"] == 5
    with fitz.open(str(out)) as doc:
        assert "10 / 14" not in doc[0].get_text()
        assert "10 / 14" in doc[1].get_text()
        assert "14 / 14" in doc[5].get_text()
