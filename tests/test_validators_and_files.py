"""Pruebas de validación real de firmas, rutas atómicas y temporales de sesión."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.exceptions import EncryptedPDFError, InvalidFileError
from app.utils.files import atomic_output_path, build_output_path, ensure_unique_path, format_bytes
from app.utils.session_temp import SessionTempManager
from app.utils.validators import validate_image, validate_pdf


def test_validate_pdf_valid(multipage_pdf: Path) -> None:
    info = validate_pdf(multipage_pdf)
    assert info.page_count == 6
    assert info.is_encrypted is False
    assert info.needs_password is False
    assert info.size_bytes > 0


def test_validate_pdf_rejects_garbage(garbage_file: Path) -> None:
    with pytest.raises(InvalidFileError, match="%PDF-"):
        validate_pdf(garbage_file)


def test_validate_pdf_rejects_empty(tmp_path: Path) -> None:
    empty = tmp_path / "vacio.pdf"
    empty.write_bytes(b"")
    with pytest.raises(InvalidFileError, match="vacío"):
        validate_pdf(empty)


def test_validate_pdf_detects_encrypted(encrypted_pdf: Path) -> None:
    with pytest.raises(EncryptedPDFError):
        validate_pdf(encrypted_pdf)
    info = validate_pdf(encrypted_pdf, allow_encrypted=True)
    assert info.needs_password is True
    assert info.is_encrypted is True


def test_validate_images_valid_and_spoofed(sample_images: dict[str, Path], tmp_path: Path) -> None:
    for key, path in sample_images.items():
        info = validate_image(path)
        assert info.width > 0 and info.height > 0
        assert info.format_name in {"JPEG", "PNG", "WEBP", "BMP"}

    spoofed = tmp_path / "fake.jpg"
    spoofed.write_text("no soy imagen", encoding="utf-8")
    with pytest.raises(InvalidFileError):
        validate_image(spoofed)


def test_ensure_unique_and_build_output_path(tmp_path: Path) -> None:
    src = tmp_path / "informe.pdf"
    src.write_bytes(b"x")
    first = build_output_path(src, "_comprimido", output_dir=tmp_path)
    assert first.name == "informe_comprimido.pdf"
    first.write_bytes(b"y")
    second = build_output_path(src, "_comprimido", output_dir=tmp_path)
    assert second.name == "informe_comprimido_2.pdf"
    assert ensure_unique_path(first) == second


def test_atomic_output_path_cleans_temp_on_error(tmp_path: Path) -> None:
    target = tmp_path / "destino.pdf"
    temp_dir = tmp_path / "tmp"
    with pytest.raises(RuntimeError, match="fallo simulado"):
        with atomic_output_path(target, temp_dir) as tmp_file:
            tmp_file.write_bytes(b"parcial")
            raise RuntimeError("fallo simulado")
    assert not target.exists()
    assert list(temp_dir.glob(".tmp_*")) == []


def test_session_temp_manager_cleans_all(tmp_path: Path) -> None:
    mgr = SessionTempManager(base_dir=tmp_path)
    with mgr.task_temp_dir("prueba") as task_dir:
        marker = task_dir / "archivo.tmp"
        marker.write_text("dato", encoding="utf-8")
        assert marker.exists()
    assert not task_dir.exists()
    session_root = mgr.session_dir
    assert session_root.exists()
    mgr.cleanup_all()
    assert not session_root.exists()


def test_format_bytes() -> None:
    assert format_bytes(512) == "512 B"
    assert "KB" in format_bytes(2048)
    assert "MB" in format_bytes(2 * 1024 * 1024)
