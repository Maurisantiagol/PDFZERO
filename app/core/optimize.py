"""Herramientas de optimización: Comprimir PDF y Reparar PDF."""

from __future__ import annotations

import io
from pathlib import Path

import fitz
from PIL import Image

from app.utils.files import atomic_output_path, build_output_path, ensure_unique_path
from app.utils.presets import COMPRESSION_PRESETS
from app.utils.session_temp import get_session_temp_manager
from app.utils.validators import validate_pdf

from .exceptions import CorruptedPDFError, EncryptedPDFError, InvalidFileError, ProcessingError
from .types import CancelCheck, ProgressCallback, ToolResult, check_cancelled, report_progress


def _resolve_temp_dir(temp_dir: Path | None, prefix: str) -> tuple[Path, bool]:
    if temp_dir is not None:
        return Path(temp_dir), False
    return get_session_temp_manager().create_task_dir(prefix), True


def _compute_image_max_dims(doc: fitz.Document, max_dpi: int) -> dict[int, tuple[int, int]]:
    """Calcula el ancho/alto máximo en píxeles por xref según su tamaño renderizado."""
    dims: dict[int, tuple[int, int]] = {}
    for page in doc:
        for img_info in page.get_images(full=True):
            xref = int(img_info[0])
            rects = page.get_image_rects(xref)
            if not rects:
                continue
            for rect in rects:
                target_w = max(16, int((abs(rect.width) / 72.0) * max_dpi))
                target_h = max(16, int((abs(rect.height) / 72.0) * max_dpi))
                prev = dims.get(xref)
                if prev is None:
                    dims[xref] = (target_w, target_h)
                else:
                    dims[xref] = (max(prev[0], target_w), max(prev[1], target_h))
    return dims


def _reencode_image(
    raw_bytes: bytes,
    target_size: tuple[int, int],
    *,
    jpeg_quality: int,
    grayscale: bool,
    has_smask: bool,
    original_size: int,
) -> bytes | None:
    """Reescala y recomprime una imagen; devuelve None si no conviene reemplazarla."""
    with Image.open(io.BytesIO(raw_bytes)) as img:
        orig_w, orig_h = img.size
        max_w, max_h = target_size

        # Evita deformar imágenes cuando el rectángulo en PDF es distinto en proporción
        scale = min(1.0, max_w / max(1, orig_w), max_h / max(1, orig_h))
        if scale < 0.99:
            new_w = max(16, int(orig_w * scale))
            new_h = max(16, int(orig_h * scale))
            work = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        else:
            work = img.copy()

        buf = io.BytesIO()
        if has_smask and not grayscale:
            if work.mode not in ("RGB", "RGBA", "L", "LA"):
                work = work.convert("RGBA")
            work.save(buf, format="PNG", optimize=True, compress_level=9)
        else:
            if grayscale:
                if work.mode in ("RGBA", "LA") or ("transparency" in work.info):
                    bg = Image.new("RGB", work.size, (255, 255, 255))
                    rgba = work.convert("RGBA")
                    bg.paste(rgba, mask=rgba.split()[3])
                    work = bg.convert("L")
                else:
                    work = work.convert("L")
            else:
                if work.mode in ("RGBA", "LA", "P"):
                    bg = Image.new("RGB", work.size, (255, 255, 255))
                    rgba = work.convert("RGBA")
                    bg.paste(rgba, mask=rgba.split()[3])
                    work = bg
                elif work.mode != "RGB":
                    work = work.convert("RGB")
            work.save(
                buf,
                format="JPEG",
                quality=max(20, min(95, int(jpeg_quality))),
                optimize=True,
                progressive=True,
            )

        encoded = buf.getvalue()
        if grayscale or len(encoded) < original_size:
            return encoded
        return None


def compress_pdf(
    input_path: Path,
    output_path: Path,
    *,
    level: str = "recommended",
    max_dpi: int | None = None,
    jpeg_quality: int | None = None,
    grayscale: bool = False,
    garbage: int = 4,
    deflate: bool = True,
    clean: bool = True,
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Comprime un PDF reduciendo imágenes incrustadas y optimizando su estructura."""
    src_path = Path(input_path)
    info = validate_pdf(src_path)
    final_path = ensure_unique_path(Path(output_path))
    work_temp, owns_temp = _resolve_temp_dir(temp_dir, "compress")

    preset = COMPRESSION_PRESETS.get(level, COMPRESSION_PRESETS["recommended"])
    eff_dpi = int(max_dpi) if max_dpi is not None else preset.max_dpi
    eff_quality = int(jpeg_quality) if jpeg_quality is not None else preset.jpeg_quality
    eff_dpi = max(36, min(600, eff_dpi))
    eff_quality = max(20, min(95, eff_quality))
    eff_garbage = max(0, min(4, int(garbage)))

    try:
        doc = fitz.open(str(src_path))
        images_optimized = 0
        images_total = 0
        try:
            report_progress(progress_cb, 8, "Analizando imágenes incrustadas...")
            target_dims = _compute_image_max_dims(doc, eff_dpi)
            fallback_dim = max(300, int(eff_dpi * 8.5))

            processed_xrefs: set[int] = set()
            all_items: list[tuple[int, int, int]] = []  # (page_index, xref, smask)
            for p_idx in range(doc.page_count):
                page = doc.load_page(p_idx)
                for img_tuple in page.get_images(full=True):
                    xref = int(img_tuple[0])
                    smask = int(img_tuple[1])
                    if xref not in processed_xrefs:
                        processed_xrefs.add(xref)
                        all_items.append((p_idx, xref, smask))

            images_total = len(all_items)
            for idx, (p_idx, xref, smask) in enumerate(all_items):
                check_cancelled(cancel_check)
                pct = 12 + int(((idx + 1) / max(1, images_total)) * 73)
                report_progress(
                    progress_cb,
                    pct,
                    f"Optimizando imagen {idx + 1} de {images_total}...",
                )
                try:
                    extracted = doc.extract_image(xref)
                except Exception:
                    continue
                if not extracted or "image" not in extracted:
                    continue

                raw_bytes: bytes = extracted["image"]
                orig_size = len(raw_bytes)
                target_size = target_dims.get(xref, (fallback_dim, fallback_dim))

                try:
                    new_bytes = _reencode_image(
                        raw_bytes,
                        target_size,
                        jpeg_quality=eff_quality,
                        grayscale=grayscale,
                        has_smask=(smask > 0),
                        original_size=orig_size,
                    )
                except Exception:
                    continue

                if new_bytes is not None:
                    try:
                        page = doc.load_page(p_idx)
                        page.replace_image(xref, stream=new_bytes)
                        images_optimized += 1
                    except Exception:
                        continue

            report_progress(progress_cb, 90, "Optimizando estructura interna del PDF...")
            with atomic_output_path(final_path, work_temp) as tmp_file:
                doc.save(
                    str(tmp_file),
                    garbage=eff_garbage,
                    deflate=deflate,
                    deflate_images=deflate,
                    deflate_fonts=deflate,
                    clean=clean,
                )
        finally:
            doc.close()

        output_bytes = final_path.stat().st_size
        # Si la compresión aumentó el tamaño y no se pidió escala de grises, conserva copia optimizada limpia
        if output_bytes >= info.size_bytes and not grayscale and images_optimized > 0:
            doc_clean = fitz.open(str(src_path))
            try:
                alt_path = work_temp / "repack.pdf"
                doc_clean.save(
                    str(alt_path),
                    garbage=eff_garbage,
                    deflate=deflate,
                    clean=clean,
                )
                if alt_path.exists() and alt_path.stat().st_size < output_bytes:
                    alt_path.replace(final_path)
                    output_bytes = final_path.stat().st_size
            finally:
                doc_clean.close()

        reduction = ((info.size_bytes - output_bytes) / info.size_bytes * 100.0) if info.size_bytes > 0 else 0.0
        report_progress(progress_cb, 100, "Compresión completada.")
        return ToolResult(
            output_paths=[final_path],
            output_dir=final_path.parent,
            input_bytes=info.size_bytes,
            output_bytes=output_bytes,
            summary=(
                f"Compresión finalizada ({reduction:.1f}% de reducción). "
                f"Imágenes optimizadas: {images_optimized}/{images_total}."
            ),
            details={
                "level": level,
                "max_dpi": eff_dpi,
                "jpeg_quality": eff_quality,
                "grayscale": grayscale,
                "images_total": images_total,
                "images_optimized": images_optimized,
            },
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)


def compress_pdfs_batch(
    input_paths: list[Path],
    output_dir: Path,
    *,
    level: str = "recommended",
    max_dpi: int | None = None,
    jpeg_quality: int | None = None,
    grayscale: bool = False,
    garbage: int = 4,
    deflate: bool = True,
    clean: bool = True,
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Comprime varios archivos PDF en lote."""
    if not input_paths:
        raise ProcessingError("Agrega al menos un archivo PDF para comprimir.")

    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    work_temp, owns_temp = _resolve_temp_dir(temp_dir, "compress_batch")

    output_paths: list[Path] = []
    total_in = 0
    total_out = 0
    total_files = len(input_paths)

    try:
        for idx, src in enumerate(input_paths):
            check_cancelled(cancel_check)
            src_path = Path(src)
            out_path = build_output_path(src_path, "_comprimido", output_dir=target_dir, extension=".pdf")

            def _sub_progress(pct: int, msg: str, i: int = idx, name: str = src_path.name) -> None:
                overall = int(((i + pct / 100.0) / max(1, total_files)) * 100)
                report_progress(progress_cb, overall, f"[{i + 1}/{total_files}] {name}: {msg}")

            res = compress_pdf(
                src_path,
                out_path,
                level=level,
                max_dpi=max_dpi,
                jpeg_quality=jpeg_quality,
                grayscale=grayscale,
                garbage=garbage,
                deflate=deflate,
                clean=clean,
                temp_dir=work_temp,
                progress_cb=_sub_progress,
                cancel_check=cancel_check,
            )
            output_paths.extend(res.output_paths)
            total_in += res.input_bytes
            total_out += res.output_bytes

        reduction = ((total_in - total_out) / total_in * 100.0) if total_in > 0 else 0.0
        report_progress(progress_cb, 100, "Compresión por lotes completada.")
        return ToolResult(
            output_paths=output_paths,
            output_dir=target_dir,
            input_bytes=total_in,
            output_bytes=total_out,
            summary=f"Se comprimieron {len(output_paths)} archivo(s) ({reduction:.1f}% de reducción total).",
            details={"files_processed": len(output_paths), "batch": True},
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)


def repair_pdf(
    input_path: Path,
    output_path: Path,
    *,
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Reescribe la estructura interna de un PDF dañado para recuperar sus páginas."""
    src_path = Path(input_path)
    if not src_path.exists() or not src_path.is_file():
        raise InvalidFileError(f"El archivo no existe: {src_path.name}")
    orig_size = src_path.stat().st_size
    if orig_size == 0:
        raise InvalidFileError(f"El archivo «{src_path.name}» está vacío (0 bytes).")

    validate_pdf(src_path, allow_encrypted=True, allow_corrupted_for_repair=True)
    final_path = ensure_unique_path(Path(output_path))
    work_temp, owns_temp = _resolve_temp_dir(temp_dir, "repair")

    try:
        report_progress(progress_cb, 15, "Analizando cabecera y tabla de referencias...")
        check_cancelled(cancel_check)

        raw = src_path.read_bytes()
        magic_idx = raw.find(b"%PDF-")
        if magic_idx == -1:
            raise InvalidFileError(f"«{src_path.name}» no contiene una firma PDF recuperable (%PDF-).")

        clean_source_path = src_path
        if magic_idx > 0:
            trimmed = work_temp / "trimmed_input.pdf"
            trimmed.write_bytes(raw[magic_idx:])
            clean_source_path = trimmed

        report_progress(progress_cb, 35, "Reconstruyendo documento con el motor MuPDF...")
        check_cancelled(cancel_check)

        src_doc = None
        try:
            src_doc = fitz.open(str(clean_source_path))
        except Exception as exc:
            raise CorruptedPDFError(
                f"No fue posible reparar «{src_path.name}». El daño es demasiado severo ({exc})."
            ) from exc

        recovered_pages = 0
        salvage_errors = 0
        try:
            if src_doc.needs_pass:
                raise EncryptedPDFError(
                    f"«{src_path.name}» está cifrado con contraseña. "
                    "Desbloquéalo primero con «Desbloquear PDF» antes de repararlo."
                )

            rebuilt = fitz.open()
            try:
                page_count = src_doc.page_count
                if page_count <= 0:
                    raise CorruptedPDFError(
                        f"No se encontraron páginas recuperables dentro de «{src_path.name}»."
                    )
                try:
                    rebuilt.insert_pdf(src_doc)
                    recovered_pages = rebuilt.page_count
                except Exception:
                    # Rescate página por página si la copia masiva falla
                    for idx in range(page_count):
                        check_cancelled(cancel_check)
                        report_progress(
                            progress_cb,
                            40 + int(((idx + 1) / max(1, page_count)) * 45),
                            f"Recuperando página {idx + 1} de {page_count}...",
                        )
                        try:
                            rebuilt.insert_pdf(src_doc, from_page=idx, to_page=idx)
                            recovered_pages += 1
                        except Exception:
                            salvage_errors += 1

                if recovered_pages == 0:
                    raise CorruptedPDFError(
                        f"No se pudo rescatar ninguna página válida de «{src_path.name}»."
                    )

                report_progress(progress_cb, 90, "Escribiendo PDF reparado...")
                with atomic_output_path(final_path, work_temp) as tmp_file:
                    rebuilt.save(str(tmp_file), garbage=4, deflate=True, clean=True)
            finally:
                rebuilt.close()
        finally:
            src_doc.close()

        output_bytes = final_path.stat().st_size
        report_progress(progress_cb, 100, "Reparación completada.")
        note = f" ({salvage_errors} página(s) irrecuperables omitidas)" if salvage_errors else ""
        return ToolResult(
            output_paths=[final_path],
            output_dir=final_path.parent,
            input_bytes=orig_size,
            output_bytes=output_bytes,
            summary=f"Se reconstruyó el documento con {recovered_pages} página(s) válida(s){note}.",
            details={
                "leading_bytes_stripped": magic_idx,
                "recovered_pages": recovered_pages,
                "salvage_errors": salvage_errors,
            },
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)
