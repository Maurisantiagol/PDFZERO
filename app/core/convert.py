"""Herramientas de conversión: Imágenes a PDF, PDF a Imágenes y Extraer texto/imágenes."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import fitz
from PIL import Image, ImageOps

from app.utils.files import atomic_output_path, ensure_unique_path
from app.utils.presets import PAGE_SIZES_PT
from app.utils.session_temp import get_session_temp_manager
from app.utils.validators import validate_image, validate_pdf

from .exceptions import ProcessingError
from .page_ranges import parse_page_range
from .types import CancelCheck, ProgressCallback, ToolResult, check_cancelled, report_progress

MM_TO_PT = 72.0 / 25.4


def _resolve_temp_dir(temp_dir: Path | None, prefix: str) -> tuple[Path, bool]:
    if temp_dir is not None:
        return Path(temp_dir), False
    return get_session_temp_manager().create_task_dir(prefix), True


def images_to_pdf(
    image_paths: list[Path],
    output_path: Path,
    *,
    page_size: str = "A4",
    orientation: str = "auto",
    margin_mm: float = 10.0,
    jpeg_quality: int = 85,
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Convierte múltiples imágenes (JPG, PNG, WEBP, BMP) en un único PDF."""
    if not image_paths:
        raise ProcessingError("Agrega al menos una imagen para crear el PDF.")

    validated = [validate_image(Path(p)) for p in image_paths]
    total_input_bytes = sum(info.size_bytes for info in validated)
    final_path = ensure_unique_path(Path(output_path))
    work_temp, owns_temp = _resolve_temp_dir(temp_dir, "img2pdf")

    margin_pt = max(0.0, float(margin_mm)) * MM_TO_PT
    quality = max(30, min(100, int(jpeg_quality)))
    base_size = PAGE_SIZES_PT.get(page_size, PAGE_SIZES_PT["A4"])

    try:
        doc = fitz.open()
        try:
            total = len(validated)
            for idx, info in enumerate(validated):
                check_cancelled(cancel_check)
                report_progress(
                    progress_cb,
                    int((idx / max(1, total)) * 90),
                    f"Procesando imagen «{info.path.name}» ({idx + 1}/{total})...",
                )
                with Image.open(info.path) as raw_img:
                    img = ImageOps.exif_transpose(raw_img)
                    if img.mode in ("RGBA", "LA") or ("transparency" in img.info):
                        bg = Image.new("RGB", img.size, (255, 255, 255))
                        rgba = img.convert("RGBA")
                        bg.paste(rgba, mask=rgba.split()[3])
                        img = bg
                    elif img.mode != "RGB":
                        img = img.convert("RGB")

                    img_w, img_h = img.size
                    buf = io.BytesIO()
                    img.save(buf, format="JPEG", quality=quality, optimize=True)
                    jpeg_bytes = buf.getvalue()

                if base_size is None:
                    # Ajustar página exactamente a la imagen (72 DPI por defecto)
                    page_w, page_h = float(img_w), float(img_h)
                    target_rect = fitz.Rect(0, 0, page_w, page_h)
                else:
                    bw, bh = base_size
                    if orientation == "landscape":
                        page_w, page_h = max(bw, bh), min(bw, bh)
                    elif orientation == "portrait":
                        page_w, page_h = min(bw, bh), max(bw, bh)
                    else:  # auto
                        if img_w > img_h:
                            page_w, page_h = max(bw, bh), min(bw, bh)
                        else:
                            page_w, page_h = min(bw, bh), max(bw, bh)

                    avail_w = max(20.0, page_w - 2.0 * margin_pt)
                    avail_h = max(20.0, page_h - 2.0 * margin_pt)
                    scale = min(avail_w / max(1.0, img_w), avail_h / max(1.0, img_h))
                    draw_w = img_w * scale
                    draw_h = img_h * scale
                    x0 = (page_w - draw_w) / 2.0
                    y0 = (page_h - draw_h) / 2.0
                    target_rect = fitz.Rect(x0, y0, x0 + draw_w, y0 + draw_h)

                page = doc.new_page(width=page_w, height=page_h)
                page.insert_image(target_rect, stream=jpeg_bytes)

            report_progress(progress_cb, 94, "Guardando archivo PDF...")
            with atomic_output_path(final_path, work_temp) as tmp_file:
                doc.save(str(tmp_file), garbage=3, deflate=True)
        finally:
            doc.close()

        output_bytes = final_path.stat().st_size
        report_progress(progress_cb, 100, "Conversión completada.")
        return ToolResult(
            output_paths=[final_path],
            output_dir=final_path.parent,
            input_bytes=total_input_bytes,
            output_bytes=output_bytes,
            summary=f"Se creó un PDF de {len(validated)} página(s) a partir de tus imágenes.",
            details={
                "images_count": len(validated),
                "page_size": page_size,
                "orientation": orientation,
            },
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)


def pdf_to_images(
    input_path: Path,
    output_dir: Path,
    *,
    image_format: str = "png",
    dpi: int = 150,
    jpeg_quality: int = 90,
    page_range: str = "",
    export_zip: bool = False,
    prefix: str = "",
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Exporta páginas de un PDF a PNG o JPG, opcionalmente empaquetadas en ZIP."""
    src_path = Path(input_path)
    info = validate_pdf(src_path)
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    work_temp, owns_temp = _resolve_temp_dir(temp_dir, "pdf2img")

    fmt = image_format.lower().strip()
    if fmt == "jpeg":
        fmt = "jpg"
    if fmt not in {"png", "jpg"}:
        raise ProcessingError("El formato de salida debe ser PNG o JPG.")

    eff_dpi = max(72, min(300, int(dpi)))
    eff_quality = max(30, min(100, int(jpeg_quality)))
    safe_prefix = (prefix or src_path.stem).strip() or src_path.stem
    selected_pages = parse_page_range(page_range, info.page_count)

    try:
        doc = fitz.open(str(src_path))
        generated: list[Path] = []
        render_dir = work_temp if export_zip else target_dir
        try:
            total = len(selected_pages)
            zoom = eff_dpi / 72.0
            matrix = fitz.Matrix(zoom, zoom)

            for i, page_idx in enumerate(selected_pages):
                check_cancelled(cancel_check)
                report_progress(
                    progress_cb,
                    int((i / max(1, total)) * (85 if export_zip else 95)),
                    f"Renderizando página {page_idx + 1} ({i + 1}/{total})...",
                )
                page = doc.load_page(page_idx)
                pix = page.get_pixmap(matrix=matrix, alpha=False)
                filename = f"{safe_prefix}_pag_{page_idx + 1:03d}.{fmt}"

                if export_zip:
                    img_path = render_dir / filename
                else:
                    img_path = ensure_unique_path(render_dir / filename)

                if fmt == "png":
                    pix.save(str(img_path))
                else:
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    img.save(str(img_path), format="JPEG", quality=eff_quality, optimize=True)
                generated.append(img_path)
        finally:
            doc.close()

        if export_zip:
            report_progress(progress_cb, 90, "Empaquetando imágenes en archivo ZIP...")
            zip_path = ensure_unique_path(target_dir / f"{safe_prefix}_imagenes.zip")
            with atomic_output_path(zip_path, work_temp) as tmp_zip:
                with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                    for file_path in generated:
                        zf.write(file_path, arcname=file_path.name)
            output_paths = [zip_path]
            output_bytes = zip_path.stat().st_size
            summary = f"Se exportaron {len(generated)} imagen(es) en «{zip_path.name}» ({eff_dpi} DPI)."
        else:
            output_paths = generated
            output_bytes = sum(p.stat().st_size for p in generated)
            summary = f"Se exportaron {len(generated)} imagen(es) {fmt.upper()} a {eff_dpi} DPI."

        report_progress(progress_cb, 100, "Exportación completada.")
        return ToolResult(
            output_paths=output_paths,
            output_dir=target_dir,
            input_bytes=info.size_bytes,
            output_bytes=output_bytes,
            summary=summary,
            details={
                "format": fmt,
                "dpi": eff_dpi,
                "images_count": len(generated),
                "zipped": export_zip,
            },
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)


def extract_from_pdf(
    input_path: Path,
    output_dir: Path,
    *,
    extract_text: bool = True,
    extract_images: bool = True,
    page_range: str = "",
    include_page_headers: bool = True,
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Extrae texto a un archivo .txt y/o todas las imágenes incrustadas a una carpeta."""
    if not extract_text and not extract_images:
        raise ProcessingError("Selecciona al menos una opción: extraer texto o extraer imágenes.")

    src_path = Path(input_path)
    info = validate_pdf(src_path)
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    work_temp, owns_temp = _resolve_temp_dir(temp_dir, "extract")
    selected_pages = parse_page_range(page_range, info.page_count)

    output_paths: list[Path] = []
    text_chars = 0
    images_saved = 0

    try:
        doc = fitz.open(str(src_path))
        try:
            total = len(selected_pages)
            text_chunks: list[str] = []
            seen_xrefs: set[int] = set()
            images_dir: Path | None = None

            if extract_images:
                images_dir = ensure_unique_path(target_dir / f"{src_path.stem}_imagenes")

            for i, page_idx in enumerate(selected_pages):
                check_cancelled(cancel_check)
                report_progress(
                    progress_cb,
                    int((i / max(1, total)) * 90),
                    f"Extrayendo contenido de la página {page_idx + 1} ({i + 1}/{total})...",
                )
                page = doc.load_page(page_idx)

                if extract_text:
                    page_text = page.get_text("text").strip()
                    if include_page_headers:
                        text_chunks.append(f"=== Página {page_idx + 1} ===\n{page_text}")
                    else:
                        text_chunks.append(page_text)
                    text_chars += len(page_text)

                if extract_images and images_dir is not None:
                    for img_info in page.get_images(full=True):
                        xref = int(img_info[0])
                        smask = int(img_info[1])
                        if xref in seen_xrefs:
                            continue
                        seen_xrefs.add(xref)
                        try:
                            if smask > 0:
                                pix_base = fitz.Pixmap(doc, xref)
                                pix_mask = fitz.Pixmap(doc, smask)
                                if pix_base.colorspace and pix_base.colorspace.n > 3:
                                    pix_base = fitz.Pixmap(fitz.csRGB, pix_base)
                                pix = fitz.Pixmap(pix_base, pix_mask)
                                images_dir.mkdir(parents=True, exist_ok=True)
                                out_img = images_dir / f"imagen_{images_saved + 1:03d}_p{page_idx + 1}.png"
                                pix.save(str(out_img))
                            else:
                                extracted = doc.extract_image(xref)
                                if not extracted or "image" not in extracted:
                                    continue
                                ext = str(extracted.get("ext", "png")).lower()
                                images_dir.mkdir(parents=True, exist_ok=True)
                                out_img = images_dir / f"imagen_{images_saved + 1:03d}_p{page_idx + 1}.{ext}"
                                out_img.write_bytes(extracted["image"])
                            output_paths.append(out_img)
                            images_saved += 1
                        except Exception:
                            continue

            if extract_text:
                txt_path = ensure_unique_path(target_dir / f"{src_path.stem}_texto.txt")
                content = "\n\n".join(text_chunks)
                with atomic_output_path(txt_path, work_temp) as tmp_txt:
                    tmp_txt.write_text(content, encoding="utf-8")
                output_paths.insert(0, txt_path)
        finally:
            doc.close()

        output_bytes = sum(p.stat().st_size for p in output_paths if p.exists())
        parts: list[str] = []
        if extract_text:
            parts.append(f"{text_chars} caracteres de texto")
        if extract_images:
            parts.append(f"{images_saved} imagen(es) incrustada(s)")
        report_progress(progress_cb, 100, "Extracción completada.")
        return ToolResult(
            output_paths=output_paths,
            output_dir=target_dir,
            input_bytes=info.size_bytes,
            output_bytes=output_bytes,
            summary="Extracción finalizada: " + " y ".join(parts) + ".",
            details={
                "text_chars": text_chars,
                "images_saved": images_saved,
                "pages_processed": len(selected_pages),
            },
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)
