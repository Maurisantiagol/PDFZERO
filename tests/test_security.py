"""Pruebas para Proteger PDF (AES-256), Desbloquear PDF y Limpiar metadatos."""

from __future__ import annotations

from pathlib import Path

import fitz
import pytest

from app.core.exceptions import EncryptedPDFError
from app.core.security import clean_metadata, inspect_metadata, protect_pdf, unlock_pdf


def test_protect_and_unlock_pdf(multipage_pdf: Path, tmp_path: Path) -> None:
    protected = tmp_path / "protegido.pdf"
    res_p = protect_pdf(
        multipage_pdf,
        protected,
        user_password="usuario_clave",
        owner_password="propietario_clave",
        allow_print=True,
        allow_copy=False,
        allow_modify=False,
    )
    assert res_p.details["encryption"] == "AES-256"

    with fitz.open(str(protected)) as doc:
        assert bool(doc.needs_pass) is True
        assert doc.authenticate("incorrecta") == 0
        assert doc.authenticate("usuario_clave") != 0
        assert bool(doc.permissions & fitz.PDF_PERM_PRINT) is True
        assert bool(doc.permissions & fitz.PDF_PERM_COPY) is False
        assert bool(doc.permissions & fitz.PDF_PERM_MODIFY) is False

    # Contraseña incorrecta al desbloquear debe fallar
    with pytest.raises(EncryptedPDFError):
        unlock_pdf(protected, tmp_path / "fail.pdf", password="mala")

    # Contraseña correcta elimina el cifrado por completo
    unlocked = tmp_path / "desbloqueado.pdf"
    unlock_pdf(protected, unlocked, password="usuario_clave")
    with fitz.open(str(unlocked)) as doc:
        assert bool(doc.needs_pass) is False
        assert bool(doc.is_encrypted) is False
        assert doc.page_count == 6


def test_protect_pdf_enforces_restrictions_without_explicit_owner_pw(
    second_pdf: Path, tmp_path: Path
) -> None:
    protected = tmp_path / "restringido.pdf"
    protect_pdf(
        second_pdf,
        protected,
        user_password="solo_lectura",
        owner_password="",
        allow_print=False,
        allow_copy=False,
        allow_modify=False,
    )
    with fitz.open(str(protected)) as doc:
        assert doc.authenticate("solo_lectura") == 2  # user password auth, not owner
        assert bool(doc.permissions & fitz.PDF_PERM_PRINT) is False
        assert bool(doc.permissions & fitz.PDF_PERM_COPY) is False


def test_inspect_and_clean_metadata(multipage_pdf: Path, tmp_path: Path) -> None:
    before = inspect_metadata(multipage_pdf)
    assert before.title == "Documento Confidencial"
    assert before.author == "Equipo LocalPDF"
    assert before.creator == "GeneratorScript"
    assert before.has_xmp is True

    cleaned = tmp_path / "limpio.pdf"
    clean_metadata(multipage_pdf, cleaned)
    after = inspect_metadata(cleaned)
    assert after.title == ""
    assert after.author == ""
    assert after.creator == ""
    assert after.subject == ""
    assert after.keywords == ""
    assert after.has_xmp is False
