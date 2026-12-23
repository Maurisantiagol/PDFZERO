"""Herramientas de seguridad: Proteger PDF (AES-256), Desbloquear PDF y Limpiar metadatos."""

from __future__ import annotations

import secrets
from pathlib import Path

import fitz

from app.utils.files import atomic_output_path, ensure_unique_path
from app.utils.session_temp import get_session_temp_manager
from app.utils.validators import validate_pdf

from .exceptions import EncryptedPDFError, ProcessingError
from .types import CancelCheck, PDFMetadata, ProgressCallback, ToolResult, check_cancelled, report_progress


def _resolve_temp_dir(temp_dir: Path | None, prefix: str) -> tuple[Path, bool]:
    if temp_dir is not None:
        return Path(temp_dir), False
    return get_session_temp_manager().create_task_dir(prefix), True


def protect_pdf(
    input_path: Path,
    output_path: Path,
    *,
    user_password: str,
    owner_password: str = "",
    allow_print: bool = True,
    allow_copy: bool = True,
    allow_modify: bool = False,
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Protege un PDF con cifrado AES-256 y permisos granulares."""
    if not user_password:
        raise ProcessingError("Debes escribir una contraseña de apertura para proteger el PDF.")

    src_path = Path(input_path)
    info = validate_pdf(src_path)
    final_path = ensure_unique_path(Path(output_path))
    work_temp, owns_temp = _resolve_temp_dir(temp_dir, "protect")

    permissions = 0
    if allow_print:
        permissions |= int(fitz.PDF_PERM_PRINT)
    if allow_copy:
        permissions |= int(fitz.PDF_PERM_COPY)
    if allow_modify:
        permissions |= int(fitz.PDF_PERM_MODIFY) | int(fitz.PDF_PERM_ANNOTATE)

    all_allowed = allow_print and allow_copy and allow_modify
    if owner_password:
        effective_owner = owner_password
    elif all_allowed:
        effective_owner = user_password
    else:
        # Si se restringen permisos sin contraseña de propietario explícita,
        # generamos una distinta para que los visores apliquen las restricciones.
        effective_owner = secrets.token_urlsafe(24)

    try:
        report_progress(progress_cb, 25, "Aplicando cifrado AES-256...")
        check_cancelled(cancel_check)
        doc = fitz.open(str(src_path))
        try:
            with atomic_output_path(final_path, work_temp) as tmp_file:
                doc.save(
                    str(tmp_file),
                    encryption=fitz.PDF_ENCRYPT_AES_256,
                    user_pw=user_password,
                    owner_pw=effective_owner,
                    permissions=permissions,
                    garbage=3,
                    deflate=True,
                )
        finally:
            doc.close()

        output_bytes = final_path.stat().st_size
        report_progress(progress_cb, 100, "Documento protegido correctamente.")
        return ToolResult(
            output_paths=[final_path],
            output_dir=final_path.parent,
            input_bytes=info.size_bytes,
            output_bytes=output_bytes,
            summary="PDF cifrado con AES-256 y permisos configurados.",
            details={
                "encryption": "AES-256",
                "allow_print": allow_print,
                "allow_copy": allow_copy,
                "allow_modify": allow_modify,
                "custom_owner_password": bool(owner_password),
            },
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)


def unlock_pdf(
    input_path: Path,
    output_path: Path,
    *,
    password: str,
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Elimina la contraseña y restricciones de un PDF ingresando su clave válida."""
    src_path = Path(input_path)
    info = validate_pdf(src_path, allow_encrypted=True)
    final_path = ensure_unique_path(Path(output_path))
    work_temp, owns_temp = _resolve_temp_dir(temp_dir, "unlock")

    try:
        report_progress(progress_cb, 25, "Verificando contraseña...")
        check_cancelled(cancel_check)
        doc = fitz.open(str(src_path))
        try:
            if doc.needs_pass:
                if not password:
                    raise EncryptedPDFError(
                        "Este documento requiere una contraseña para desbloquearse."
                    )
                auth_result = doc.authenticate(password)
                if auth_result == 0:
                    raise EncryptedPDFError(
                        "La contraseña ingresada no es correcta. Verifica e inténtalo de nuevo."
                    )

            report_progress(progress_cb, 70, "Eliminando cifrado y restricciones...")
            with atomic_output_path(final_path, work_temp) as tmp_file:
                doc.save(
                    str(tmp_file),
                    encryption=fitz.PDF_ENCRYPT_NONE,
                    garbage=3,
                    deflate=True,
                )
        finally:
            doc.close()

        output_bytes = final_path.stat().st_size
        report_progress(progress_cb, 100, "PDF desbloqueado correctamente.")
        return ToolResult(
            output_paths=[final_path],
            output_dir=final_path.parent,
            input_bytes=info.size_bytes,
            output_bytes=output_bytes,
            summary="Se eliminó la protección y restricciones del documento.",
            details={"was_encrypted": info.is_encrypted},
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)


def inspect_metadata(input_path: Path) -> PDFMetadata:
    """Lee y devuelve los metadatos actuales (estándar y XMP) de un PDF."""
    src_path = Path(input_path)
    validate_pdf(src_path)
    doc = fitz.open(str(src_path))
    try:
        meta = doc.metadata or {}
        try:
            xmp = doc.get_xml_metadata() or ""
        except Exception:
            xmp = ""
        clean_dict = {str(k): str(v or "") for k, v in meta.items()}
        return PDFMetadata(
            title=clean_dict.get("title", ""),
            author=clean_dict.get("author", ""),
            subject=clean_dict.get("subject", ""),
            keywords=clean_dict.get("keywords", ""),
            creator=clean_dict.get("creator", ""),
            producer=clean_dict.get("producer", ""),
            creation_date=clean_dict.get("creationDate", ""),
            mod_date=clean_dict.get("modDate", ""),
            has_xmp=bool(xmp.strip()),
            xmp_length=len(xmp),
            raw_dict=clean_dict,
        )
    finally:
        doc.close()


def clean_metadata(
    input_path: Path,
    output_path: Path,
    *,
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Borra metadatos estándar, XMP y miniaturas incrustadas de un documento PDF."""
    src_path = Path(input_path)
    info = validate_pdf(src_path)
    final_path = ensure_unique_path(Path(output_path))
    work_temp, owns_temp = _resolve_temp_dir(temp_dir, "metadata")

    try:
        before = inspect_metadata(src_path)
        report_progress(progress_cb, 30, "Eliminando metadatos estándar y XML/XMP...")
        check_cancelled(cancel_check)

        doc = fitz.open(str(src_path))
        try:
            doc.set_metadata({})
            try:
                doc.del_xml_metadata()
            except Exception:
                pass
            try:
                doc.scrub(
                    metadata=True,
                    xml_metadata=True,
                    thumbnails=True,
                    attached_files=False,
                    embedded_files=False,
                    hidden_text=False,
                    redactions=False,
                )
            except TypeError:
                # Compatibilidad entre versiones de PyMuPDF
                doc.scrub(metadata=True, xml_metadata=True, thumbnails=True)

            report_progress(progress_cb, 85, "Guardando documento limpio...")
            with atomic_output_path(final_path, work_temp) as tmp_file:
                doc.save(str(tmp_file), garbage=4, deflate=True, clean=True)
        finally:
            doc.close()

        output_bytes = final_path.stat().st_size
        report_progress(progress_cb, 100, "Metadatos eliminados correctamente.")
        return ToolResult(
            output_paths=[final_path],
            output_dir=final_path.parent,
            input_bytes=info.size_bytes,
            output_bytes=output_bytes,
            summary="Se borraron todos los metadatos y datos XMP del documento.",
            details={
                "had_metadata": not before.is_empty,
                "removed_xmp_bytes": before.xmp_length,
            },
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)
