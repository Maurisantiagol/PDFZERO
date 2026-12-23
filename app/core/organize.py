"""Herramientas de organización: Unir, Dividir y Organizar páginas."""

from __future__ import annotations

from pathlib import Path

import fitz

from app.utils.files import atomic_output_path, ensure_unique_path
from app.utils.session_temp import get_session_temp_manager
from app.utils.validators import validate_pdf

from .exceptions import PageRangeError, ProcessingError
from .page_ranges import parse_multi_ranges, parse_page_range
from .types import (
    CancelCheck,
    MergeInput,
    PageOperation,
    ProgressCallback,
    ToolResult,
    check_cancelled,
    report_progress,
)


def _resolve_temp_dir(temp_dir: Path | None) -> tuple[Path, bool]:
    if temp_dir is not None:
        return Path(temp_dir), False
    return get_session_temp_manager().create_task_dir("organize"), True


def merge_pdfs(
    inputs: list[MergeInput],
    output_path: Path,
    *,
    add_bookmarks: bool = False,
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Une múltiples PDFs respetando orden, rangos por archivo y marcadores opcionales."""
    if not inputs:
        raise ProcessingError("Agrega al menos un archivo PDF para unir.")

    for item in inputs:
        validate_pdf(item.path)

    total_input_bytes = sum(Path(item.path).stat().st_size for item in inputs)
    final_path = ensure_unique_path(Path(output_path))
    work_temp, owns_temp = _resolve_temp_dir(temp_dir)

    try:
        merged = fitz.open()
        toc: list[list[object]] = []
        current_page = 0
        total_files = len(inputs)

        try:
            for idx, item in enumerate(inputs):
                check_cancelled(cancel_check)
                src_path = Path(item.path)
                report_progress(
                    progress_cb,
                    int((idx / max(1, total_files)) * 90),
                    f"Uniendo «{src_path.name}» ({idx + 1}/{total_files})...",
                )
                src_doc = fitz.open(str(src_path))
                try:
                    page_indices = parse_page_range(item.page_range or "", src_doc.page_count)
                    bookmark_start = current_page + 1
                    for p_idx in page_indices:
                        check_cancelled(cancel_check)
                        merged.insert_pdf(src_doc, from_page=p_idx, to_page=p_idx)
                        current_page += 1
                    if add_bookmarks and page_indices:
                        title = (item.bookmark_title or src_path.stem).strip() or src_path.stem
                        toc.append([1, title, bookmark_start])
                finally:
                    src_doc.close()

            if merged.page_count == 0:
                raise ProcessingError("No se añadieron páginas al documento unido.")

            if add_bookmarks and toc:
                merged.set_toc(toc)

            report_progress(progress_cb, 94, "Guardando archivo unido...")
            with atomic_output_path(final_path, work_temp) as tmp_file:
                merged.save(str(tmp_file), garbage=3, deflate=True)
        finally:
            merged.close()

        output_bytes = final_path.stat().st_size
        report_progress(progress_cb, 100, "Unión completada.")
        return ToolResult(
            output_paths=[final_path],
            output_dir=final_path.parent,
            input_bytes=total_input_bytes,
            output_bytes=output_bytes,
            summary=f"Se unieron {total_files} archivo(s) en {current_page} página(s).",
            details={
                "files_merged": total_files,
                "total_pages": current_page,
                "bookmarks_added": len(toc) if add_bookmarks else 0,
            },
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)


def split_pdf(
    input_path: Path,
    output_dir: Path,
    *,
    mode: str = "range",
    page_range: str = "",
    every_n: int = 1,
    multi_ranges: str = "",
    prefix: str = "",
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Divide un PDF por rango único, páginas individuales, cada N páginas o múltiples rangos."""
    src_path = Path(input_path)
    info = validate_pdf(src_path)
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    work_temp, owns_temp = _resolve_temp_dir(temp_dir)
    safe_prefix = (prefix or src_path.stem).strip() or src_path.stem

    try:
        groups: list[tuple[str, list[int]]] = []
        total_pages = info.page_count

        if mode == "range":
            if not page_range.strip():
                raise PageRangeError("Indica el rango de páginas a extraer (ejemplo: «1-3, 5»).")
            selected = parse_page_range(page_range, total_pages)
            groups.append((f"{safe_prefix}_dividido.pdf", selected))
        elif mode == "individual":
            for idx in range(total_pages):
                groups.append((f"{safe_prefix}_pag_{idx + 1:03d}.pdf", [idx]))
        elif mode == "every_n":
            step = int(every_n)
            if step < 1:
                raise PageRangeError("El valor «cada N páginas» debe ser al menos 1.")
            part = 1
            for start in range(0, total_pages, step):
                end = min(total_pages, start + step)
                groups.append((f"{safe_prefix}_parte_{part:02d}_p{start + 1}-{end}.pdf", list(range(start, end))))
                part += 1
        elif mode == "multi_ranges":
            parsed_groups = parse_multi_ranges(multi_ranges, total_pages)
            for idx, page_list in enumerate(parsed_groups, start=1):
                groups.append((f"{safe_prefix}_rango_{idx:02d}.pdf", page_list))
        else:
            raise ProcessingError(f"Modo de división desconocido: {mode}")

        output_paths: list[Path] = []
        src_doc = fitz.open(str(src_path))
        try:
            total_groups = len(groups)
            for i, (filename, page_indices) in enumerate(groups):
                check_cancelled(cancel_check)
                report_progress(
                    progress_cb,
                    int((i / max(1, total_groups)) * 95),
                    f"Creando archivo {i + 1} de {total_groups}...",
                )
                out_path = ensure_unique_path(target_dir / filename)
                out_doc = fitz.open()
                try:
                    for p_idx in page_indices:
                        out_doc.insert_pdf(src_doc, from_page=p_idx, to_page=p_idx)
                    with atomic_output_path(out_path, work_temp) as tmp_file:
                        out_doc.save(str(tmp_file), garbage=3, deflate=True)
                finally:
                    out_doc.close()
                output_paths.append(out_path)
        finally:
            src_doc.close()

        output_bytes = sum(p.stat().st_size for p in output_paths)
        report_progress(progress_cb, 100, "División completada.")
        return ToolResult(
            output_paths=output_paths,
            output_dir=target_dir,
            input_bytes=info.size_bytes,
            output_bytes=output_bytes,
            summary=f"Se generaron {len(output_paths)} archivo(s) a partir de {total_pages} página(s).",
            details={"mode": mode, "files_created": len(output_paths)},
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)


def organize_pdf(
    input_path: Path,
    output_path: Path,
    operations: list[PageOperation],
    *,
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Reordena, rota, elimina (por omisión) o extrae páginas según las operaciones indicadas."""
    if not operations:
        raise ProcessingError("Debes conservar o seleccionar al menos una página.")

    src_path = Path(input_path)
    info = validate_pdf(src_path)
    final_path = ensure_unique_path(Path(output_path))
    work_temp, owns_temp = _resolve_temp_dir(temp_dir)

    try:
        src_doc = fitz.open(str(src_path))
        out_doc = fitz.open()
        try:
            total_ops = len(operations)
            for idx, op in enumerate(operations):
                check_cancelled(cancel_check)
                if op.page_index < 0 or op.page_index >= src_doc.page_count:
                    raise PageRangeError(
                        f"Índice de página inválido: {op.page_index + 1} (documento con {src_doc.page_count} páginas)."
                    )
                report_progress(
                    progress_cb,
                    int((idx / max(1, total_ops)) * 90),
                    f"Aplicando cambios a la página {idx + 1} de {total_ops}...",
                )
                out_doc.insert_pdf(src_doc, from_page=op.page_index, to_page=op.page_index)
                extra_rot = int(op.rotation) % 360
                if extra_rot not in (0, 90, 180, 270):
                    raise ProcessingError(f"Ángulo de rotación inválido ({op.rotation}°). Usa 0, 90, 180 o 270.")
                if extra_rot:
                    page = out_doc[-1]
                    page.set_rotation((page.rotation + extra_rot) % 360)

            report_progress(progress_cb, 94, "Guardando documento organizado...")
            with atomic_output_path(final_path, work_temp) as tmp_file:
                out_doc.save(str(tmp_file), garbage=3, deflate=True)
        finally:
            out_doc.close()
            src_doc.close()

        output_bytes = final_path.stat().st_size
        report_progress(progress_cb, 100, "Organización completada.")
        return ToolResult(
            output_paths=[final_path],
            output_dir=final_path.parent,
            input_bytes=info.size_bytes,
            output_bytes=output_bytes,
            summary=f"Documento guardado con {len(operations)} página(s) (original: {info.page_count}).",
            details={"original_pages": info.page_count, "result_pages": len(operations)},
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)
