"""Pruebas para Imágenes a PDF, PDF a Imágenes y Extraer texto/imágenes."""

from __future__ import annotations

import zipfile
from pathlib import Path

import fitz
from PIL import Image

from app.core.convert import extract_from_pdf, images_to_pdf, pdf_to_images


def test_images_to_pdf_all_formats_and_sizes(sample_images: dict[str, Path], tmp_path: Path) -> None:
    imgs = [sample_images["jpg"], sample_images["png"], sample_images["webp"], sample_images["bmp"]]

    out_a4 = tmp_path / "imgs_a4.pdf"
    res = images_to_pdf(imgs, out_a4, page_size="A4", orientation="auto", margin_mm=10, jpeg_quality=85)
    assert res.output_paths == [out_a4]
    with fitz.open(str(out_a4)) as d:
        assert d.page_count == 4
        # Primera imagen 600x400 (horizontal) -> ancho > alto
        assert d[0].rect.width > d[0].rect.height
        # Tercera imagen 500x700 (vertical) -> alto > ancho
        assert d[2].rect.height > d[2].rect.width

    out_fit = tmp_path / "imgs_fit.pdf"
    images_to_pdf([sample_images["jpg"]], out_fit, page_size="Ajustar a imagen")
    with fitz.open(str(out_fit)) as d:
        assert round(d[0].rect.width) == 600
        assert round(d[0].rect.height) == 400


def test_pdf_to_images_png_jpg_dpi_and_zip(multipage_pdf: Path, tmp_path: Path) -> None:
    r_low = pdf_to_images(multipage_pdf, tmp_path / "dpi72", image_format="png", dpi=72, page_range="1")
    r_high = pdf_to_images(multipage_pdf, tmp_path / "dpi200", image_format="jpg", dpi=200, page_range="1", jpeg_quality=85)

    with Image.open(r_low.output_paths[0]) as im_low, Image.open(r_high.output_paths[0]) as im_high:
        assert im_high.width > im_low.width
        assert im_high.height > im_low.height

    r_zip = pdf_to_images(
        multipage_pdf,
        tmp_path / "zip_out",
        image_format="png",
        dpi=96,
        page_range="1-3",
        export_zip=True,
    )
    assert len(r_zip.output_paths) == 1
    assert r_zip.output_paths[0].suffix == ".zip"
    with zipfile.ZipFile(r_zip.output_paths[0], "r") as zf:
        assert len(zf.namelist()) == 3


def test_extract_text_and_images(multipage_pdf: Path, tmp_path: Path) -> None:
    res = extract_from_pdf(
        multipage_pdf,
        tmp_path / "ext",
        extract_text=True,
        extract_images=True,
    )
    txt_files = [p for p in res.output_paths if p.suffix == ".txt"]
    img_files = [p for p in res.output_paths if p.suffix.lower() in {".png", ".jpg", ".jpeg"}]
    assert len(txt_files) == 1
    content = txt_files[0].read_text(encoding="utf-8")
    assert "PAGINA_MARCADOR_1" in content
    assert "PAGINA_MARCADOR_6" in content
    assert len(img_files) >= 1
    with Image.open(img_files[0]) as im:
        assert im.width > 0
