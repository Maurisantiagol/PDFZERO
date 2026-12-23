"""Fixtures dinámicas de pytest para PDFs e imágenes de prueba (sin binarios en Git)."""

from __future__ import annotations

import random
from pathlib import Path

import fitz
import pytest
from PIL import Image, ImageDraw


def _make_noisy_image(width: int, height: int, seed: int = 42) -> Image.Image:
    """Genera una imagen detallada y pesada (ideal para comprobar compresión real)."""
    rng = random.Random(seed)
    img = Image.new("RGB", (width, height), (30, 80, 160))
    draw = ImageDraw.Draw(img)
    for _ in range(900):
        x0 = rng.randint(0, width - 20)
        y0 = rng.randint(0, height - 20)
        x1 = x0 + rng.randint(10, 120)
        y1 = y0 + rng.randint(10, 120)
        color = (rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255))
        draw.rectangle([x0, y0, x1, y1], fill=color)
    return img


@pytest.fixture()
def multipage_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "multipage.pdf"
    doc = fitz.open()
    for i in range(6):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 90), f"PAGINA_MARCADOR_{i + 1}", fontsize=18)
        page.insert_text((72, 130), f"Contenido de prueba para la hoja numero {i + 1}.", fontsize=12)
        if i == 1:
            img = _make_noisy_image(240, 180, seed=7)
            img_file = tmp_path / "_embed_small.png"
            img.save(img_file, format="PNG")
            page.insert_image(fitz.Rect(72, 180, 290, 340), filename=str(img_file))
            img_file.unlink()
    doc.set_metadata(
        {
            "title": "Documento Confidencial",
            "author": "Equipo LocalPDF",
            "subject": "Pruebas automatizadas",
            "keywords": "pdf, local, test",
            "creator": "GeneratorScript",
            "producer": "PyMuPDF",
        }
    )
    xmp = (
        '<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description xmlns:dc="http://purl.org/dc/elements/1.1/">'
        "<dc:creator>Equipo LocalPDF XMP</dc:creator>"
        "</rdf:Description></rdf:RDF></x:xmpmeta>"
        '<?xpacket end="w"?>'
    )
    doc.set_xml_metadata(xmp)
    doc.save(str(path))
    doc.close()
    return path


@pytest.fixture()
def second_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "segundo.pdf"
    doc = fitz.open()
    for i in range(3):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 90), f"SEGUNDO_DOC_{i + 1}", fontsize=18)
    doc.save(str(path))
    doc.close()
    return path


@pytest.fixture()
def heavy_image_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "pesado.pdf"
    doc = fitz.open()
    for i in range(2):
        page = doc.new_page(width=595, height=842)
        page.insert_text((50, 50), f"Imagen pesada {i + 1}")
        img = _make_noisy_image(1400, 1000, seed=100 + i)
        img_file = tmp_path / f"_heavy_{i}.png"
        img.save(img_file, format="PNG")
        page.insert_image(fitz.Rect(40, 80, 555, 450), filename=str(img_file))
        img_file.unlink()
    doc.save(str(path))
    doc.close()
    return path


@pytest.fixture()
def encrypted_pdf(tmp_path: Path, multipage_pdf: Path) -> Path:
    path = tmp_path / "cifrado.pdf"
    doc = fitz.open(str(multipage_pdf))
    doc.save(
        str(path),
        encryption=fitz.PDF_ENCRYPT_AES_256,
        user_pw="abrir123",
        owner_pw="admin456",
        permissions=int(fitz.PDF_PERM_PRINT),
    )
    doc.close()
    return path


@pytest.fixture()
def damaged_pdf(tmp_path: Path, second_pdf: Path) -> Path:
    path = tmp_path / "danado.pdf"
    valid_bytes = second_pdf.read_bytes()
    # Anteponer bytes basura y alterar el puntero startxref para simular daño real
    corrupted = b"CORRUPT_PREFIX_BYTES_0123456789\r\n" + valid_bytes.replace(b"startxref\n", b"startxref\n999999\n")
    path.write_bytes(corrupted)
    return path


@pytest.fixture()
def garbage_file(tmp_path: Path) -> Path:
    path = tmp_path / "no_es_pdf.pdf"
    path.write_bytes(b"Este archivo no es un PDF real, solo texto plano.")
    return path


@pytest.fixture()
def sample_images(tmp_path: Path) -> dict[str, Path]:
    paths: dict[str, Path] = {}

    jpg_path = tmp_path / "foto.jpg"
    Image.new("RGB", (600, 400), (220, 80, 60)).save(jpg_path, format="JPEG", quality=92)
    paths["jpg"] = jpg_path

    png_path = tmp_path / "logo.png"
    png_img = Image.new("RGBA", (400, 300), (30, 120, 220, 200))
    ImageDraw.Draw(png_img).ellipse([80, 50, 320, 250], fill=(255, 255, 255, 255))
    png_img.save(png_path, format="PNG")
    paths["png"] = png_path

    webp_path = tmp_path / "banner.webp"
    Image.new("RGB", (500, 700), (40, 170, 100)).save(webp_path, format="WEBP")
    paths["webp"] = webp_path

    bmp_path = tmp_path / "bitmap.bmp"
    Image.new("RGB", (320, 240), (160, 90, 210)).save(bmp_path, format="BMP")
    paths["bmp"] = bmp_path

    return paths
