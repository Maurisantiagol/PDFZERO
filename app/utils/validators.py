"""Validación real de firmas de archivo para PDF e imágenes."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz
from PIL import Image, UnidentifiedImageError

from app.core.exceptions import CorruptedPDFError, EncryptedPDFError, InvalidFileError

SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
_PDF_MAGIC = b"%PDF-"


@dataclass(slots=True)
class PDFInfo:
    """Información básica verificada de un documento PDF."""

    path: Path
    size_bytes: int
    page_count: int
    is_encrypted: bool
    needs_password: bool
    pdf_version: str


@dataclass(slots=True)
class ImageInfo:
    """Información básica verificada de una imagen."""

    path: Path
    size_bytes: int
    width: int
    height: int
    format_name: str


def _detect_pdf_header(path: Path, scan_limit: int) -> str | None:
    with path.open("rb") as fh:
        head = fh.read(scan_limit)
    idx = head.find(_PDF_MAGIC)
    if idx == -1:
        return None
    end = min(len(head), idx + 8)
    raw_version = head[idx + 5 : end].decode("ascii", errors="ignore").strip()
    version = "".join(ch for ch in raw_version if ch.isdigit() or ch == ".")
    return version or "desconocida"


def validate_pdf(
    path: Path,
    *,
    allow_encrypted: bool = False,
    allow_corrupted_for_repair: bool = False,
) -> PDFInfo:
    """Valida firma %PDF-, legibilidad y estado de cifrado de un archivo PDF."""
    pdf_path = Path(path)
    if not pdf_path.exists() or not pdf_path.is_file():
        raise InvalidFileError(f"El archivo no existe o no es válido: {pdf_path.name}")

    size_bytes = pdf_path.stat().st_size
    if size_bytes == 0:
        raise InvalidFileError(f"El archivo «{pdf_path.name}» está vacío (0 bytes).")

    scan_limit = 65536 if allow_corrupted_for_repair else 1024
    version = _detect_pdf_header(pdf_path, scan_limit=scan_limit)
    if version is None:
        raise InvalidFileError(
            f"«{pdf_path.name}» no parece ser un archivo PDF válido (falta la firma %PDF-). "
            "Verifica que el archivo no esté renombrado o dañado."
        )

    doc = None
    try:
        doc = fitz.open(str(pdf_path))
        is_encrypted = bool(doc.is_encrypted)
        needs_password = bool(doc.needs_pass)
        page_count = int(doc.page_count)
    except Exception as exc:
        if allow_corrupted_for_repair:
            return PDFInfo(
                path=pdf_path,
                size_bytes=size_bytes,
                page_count=0,
                is_encrypted=False,
                needs_password=False,
                pdf_version=version,
            )
        raise CorruptedPDFError(
            f"No se pudo leer «{pdf_path.name}». El documento podría estar dañado ({exc}). "
            "Prueba primero con la herramienta «Reparar PDF»."
        ) from exc
    finally:
        if doc is not None:
            doc.close()

    if needs_password and not allow_encrypted:
        raise EncryptedPDFError(
            f"«{pdf_path.name}» está protegido con contraseña. "
            "Usa primero la herramienta «Desbloquear PDF» para quitar la protección."
        )

    if page_count == 0 and not needs_password and not allow_corrupted_for_repair:
        raise CorruptedPDFError(
            f"«{pdf_path.name}» no contiene páginas legibles. "
            "Puedes intentar recuperarlo con «Reparar PDF»."
        )

    return PDFInfo(
        path=pdf_path,
        size_bytes=size_bytes,
        page_count=page_count,
        is_encrypted=is_encrypted,
        needs_password=needs_password,
        pdf_version=version,
    )


def _match_image_magic(head: bytes) -> str | None:
    if head.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "WEBP"
    if head.startswith(b"BM"):
        return "BMP"
    return None


def validate_image(path: Path) -> ImageInfo:
    """Valida firma binaria y decodificación real con Pillow para JPG, PNG, WEBP o BMP."""
    img_path = Path(path)
    if not img_path.exists() or not img_path.is_file():
        raise InvalidFileError(f"La imagen no existe o no es válida: {img_path.name}")

    size_bytes = img_path.stat().st_size
    if size_bytes == 0:
        raise InvalidFileError(f"La imagen «{img_path.name}» está vacía (0 bytes).")

    with img_path.open("rb") as fh:
        head = fh.read(16)
    detected_magic = _match_image_magic(head)
    if detected_magic is None:
        raise InvalidFileError(
            f"«{img_path.name}» no tiene una firma de imagen válida. "
            "Solo se admiten archivos reales en formato JPG, PNG, WEBP o BMP."
        )

    try:
        with Image.open(img_path) as img:
            img.verify()
        with Image.open(img_path) as img:
            width, height = img.size
            fmt = (img.format or detected_magic).upper()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise InvalidFileError(
            f"No se pudo abrir la imagen «{img_path.name}». El archivo parece dañado ({exc})."
        ) from exc

    if fmt not in {"JPEG", "PNG", "WEBP", "BMP"}:
        raise InvalidFileError(
            f"Formato de imagen no compatible ({fmt}) en «{img_path.name}». "
            "Usa JPG, PNG, WEBP o BMP."
        )

    return ImageInfo(
        path=img_path,
        size_bytes=size_bytes,
        width=width,
        height=height,
        format_name=fmt,
    )
