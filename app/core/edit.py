"""Herramientas de edición y marcado: Marca de agua y Numeración de páginas."""

from __future__ import annotations

import io
from pathlib import Path

import fitz
from PIL import Image

from app.utils.files import atomic_output_path, ensure_unique_path
from app.utils.session_temp import get_session_temp_manager
from app.utils.validators import validate_image, validate_pdf

from .exceptions import ProcessingError
from .page_ranges import parse_page_range
from .types import CancelCheck, ProgressCallback, ToolResult, check_cancelled, report_progress


def _resolve_temp_dir(temp_dir: Path | None, prefix: str) -> tuple[Path, bool]:
    if temp_dir is not None:
        return Path(temp_dir), False
    return get_session_temp_manager().create_task_dir(prefix), True


def _hex_to_rgb(color_hex: str) -> tuple[float, float, float]:
    raw = (color_hex or "#6B7280").strip().lstrip("#")
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    if len(raw) != 6:
        return (0.42, 0.45, 0.50)
    try:
        r = int(raw[0:2], 16) / 255.0
        g = int(raw[2:4], 16) / 255.0
        b = int(raw[4:6], 16) / 255.0
        return (r, g, b)
    except ValueError:
        return (0.42, 0.45, 0.50)


def _compute_anchor(rect: fitz.Rect, position: str, pad: float = 42.0) -> tuple[float, float]:
    if position == "top_left":
        return rect.x0 + pad, rect.y0 + pad
    if position == "top_right":
        return rect.x1 - pad, rect.y0 + pad
    if position == "bottom_left":
        return rect.x0 + pad, rect.y1 - pad
    if position == "bottom_right":
        return rect.x1 - pad, rect.y1 - pad
    return rect.x0 + rect.width / 2.0, rect.y0 + rect.height / 2.0


def add_watermark(
    input_path: Path,
    output_path: Path,
    *,
    mode: str = "text",
    text: str = "CONFIDENCIAL",
    image_path: Path | None = None,
    position: str = "diagonal",
    opacity: float = 0.30,
    angle: float | None = None,
    font_size: int = 48,
    image_scale: float = 0.35,
    color_hex: str = "#6B7280",
    overlay: bool = True,
    page_range: str = "",
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Agrega una marca de agua de texto o imagen con opacidad, ángulo y capa configurables."""
    src_path = Path(input_path)
    info = validate_pdf(src_path)
    final_path = ensure_unique_path(Path(output_path))
    work_temp, owns_temp = _resolve_temp_dir(temp_dir, "watermark")

    eff_opacity = max(0.05, min(1.0, float(opacity)))
    eff_angle = float(angle) if angle is not None else (45.0 if position == "diagonal" else 0.0)
    selected_pages = set(parse_page_range(page_range, info.page_count))
    rgb = _hex_to_rgb(color_hex)

    wm_img_bytes: bytes | None = None
    wm_img_ratio = 1.0
    if mode == "image":
        if image_path is None:
            raise ProcessingError("Selecciona una imagen para usar como marca de agua.")
        validate_image(Path(image_path))
        with Image.open(image_path) as img:
            rgba = img.convert("RGBA")
            if eff_opacity < 0.999:
                r_ch, g_ch, b_ch, a_ch = rgba.split()
                a_ch = a_ch.point(lambda p: int(p * eff_opacity))
                rgba = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_ch))
            if abs(eff_angle) > 0.01:
                rgba = rgba.rotate(eff_angle, expand=True, resample=Image.Resampling.BICUBIC)
            wm_img_ratio = rgba.height / max(1.0, float(rgba.width))
            buf = io.BytesIO()
            rgba.save(buf, format="PNG")
            wm_img_bytes = buf.getvalue()
    elif mode == "text":
        if not text.strip():
            raise ProcessingError("Escribe el texto de la marca de agua.")
    else:
        raise ProcessingError(f"Tipo de marca de agua no compatible: {mode}")

    try:
        doc = fitz.open(str(src_path))
        applied_count = 0
        try:
            total = doc.page_count
            eff_font_size = max(8, min(180, int(font_size)))
            eff_scale = max(0.05, min(1.0, float(image_scale)))

            for idx in range(total):
                check_cancelled(cancel_check)
                if idx not in selected_pages:
                    continue
                report_progress(
                    progress_cb,
                    int(((idx + 1) / max(1, total)) * 90),
                    f"Aplicando marca de agua a la página {idx + 1} de {total}...",
                )
                page = doc.load_page(idx)
                rect = page.rect
                cx, cy = _compute_anchor(rect, position, pad=max(36.0, eff_font_size * 0.8))

                if mode == "text":
                    label = text.strip()
                    text_w = fitz.get_text_length(label, fontname="helv", fontsize=eff_font_size)
                    if position in ("top_left", "bottom_left"):
                        origin_x = cx
                    elif position in ("top_right", "bottom_right"):
                        origin_x = cx - text_w
                    else:
                        origin_x = cx - text_w / 2.0
                    origin_y = cy + eff_font_size * 0.32
                    pivot = fitz.Point(origin_x + text_w / 2.0, origin_y - eff_font_size * 0.32)
                    rot_matrix = fitz.Matrix(-eff_angle)
                    page.insert_text(
                        fitz.Point(origin_x, origin_y),
                        label,
                        fontname="helv",
                        fontsize=eff_font_size,
                        color=rgb,
                        fill_opacity=eff_opacity,
                        morph=(pivot, rot_matrix) if abs(eff_angle) > 0.01 else None,
                        overlay=overlay,
                    )
                else:
                    assert wm_img_bytes is not None
                    draw_w = rect.width * eff_scale
                    draw_h = draw_w * wm_img_ratio
                    if draw_h > rect.height * 0.85:
                        draw_h = rect.height * 0.85
                        draw_w = draw_h / max(0.01, wm_img_ratio)
                    if position == "top_left":
                        target = fitz.Rect(32, 32, 32 + draw_w, 32 + draw_h)
                    elif position == "top_right":
                        target = fitz.Rect(rect.width - 32 - draw_w, 32, rect.width - 32, 32 + draw_h)
                    elif position == "bottom_left":
                        target = fitz.Rect(32, rect.height - 32 - draw_h, 32 + draw_w, rect.height - 32)
                    elif position == "bottom_right":
                        target = fitz.Rect(
                            rect.width - 32 - draw_w,
                            rect.height - 32 - draw_h,
                            rect.width - 32,
                            rect.height - 32,
                        )
                    else:
                        target = fitz.Rect(cx - draw_w / 2.0, cy - draw_h / 2.0, cx + draw_w / 2.0, cy + draw_h / 2.0)
                    page.insert_image(target, stream=wm_img_bytes, overlay=overlay)

                applied_count += 1

            report_progress(progress_cb, 94, "Guardando PDF con marca de agua...")
            with atomic_output_path(final_path, work_temp) as tmp_file:
                doc.save(str(tmp_file), garbage=3, deflate=True)
        finally:
            doc.close()

        output_bytes = final_path.stat().st_size
        report_progress(progress_cb, 100, "Marca de agua aplicada.")
        return ToolResult(
            output_paths=[final_path],
            output_dir=final_path.parent,
            input_bytes=info.size_bytes,
            output_bytes=output_bytes,
            summary=f"Se aplicó la marca de agua en {applied_count} página(s).",
            details={
                "mode": mode,
                "position": position,
                "opacity": eff_opacity,
                "angle": eff_angle,
                "overlay": overlay,
                "pages_watermarked": applied_count,
            },
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)


def add_page_numbers(
    input_path: Path,
    output_path: Path,
    *,
    format_style: str = "simple",
    vertical_pos: str = "bottom",
    horizontal_pos: str = "center",
    start_number: int = 1,
    skip_first_page: bool = False,
    margin_x: float = 36.0,
    margin_y: float = 24.0,
    font_name: str = "helv",
    font_size: int = 11,
    color_hex: str = "#374151",
    page_range: str = "",
    temp_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> ToolResult:
    """Agrega numeración configurable en encabezado o pie de página."""
    src_path = Path(input_path)
    info = validate_pdf(src_path)
    final_path = ensure_unique_path(Path(output_path))
    work_temp, owns_temp = _resolve_temp_dir(temp_dir, "numbers")

    selected_pages = set(parse_page_range(page_range, info.page_count))
    rgb = _hex_to_rgb(color_hex)
    eff_font = font_name if font_name in {"helv", "tiro", "cour"} else "helv"
    eff_size = max(6, min(48, int(font_size)))
    mx = max(4.0, float(margin_x))
    my = max(4.0, float(margin_y))
    start_num = max(0, int(start_number))

    try:
        doc = fitz.open(str(src_path))
        numbered_count = 0
        try:
            total = doc.page_count
            effective_total = start_num + total - 1 - (1 if skip_first_page and total > 0 else 0)

            for idx in range(total):
                check_cancelled(cancel_check)
                if skip_first_page and idx == 0:
                    continue
                if idx not in selected_pages:
                    continue

                report_progress(
                    progress_cb,
                    int(((idx + 1) / max(1, total)) * 90),
                    f"Numerando página {idx + 1} de {total}...",
                )
                page_number = start_num + idx - (1 if skip_first_page else 0)
                if format_style == "slash":
                    label = f"{page_number} / {effective_total}"
                elif format_style == "full":
                    label = f"Página {page_number} de {effective_total}"
                else:
                    label = f"{page_number}"

                page = doc.load_page(idx)
                rect = page.rect
                text_w = fitz.get_text_length(label, fontname=eff_font, fontsize=eff_size)

                if horizontal_pos == "left":
                    x = rect.x0 + mx
                elif horizontal_pos == "right":
                    x = rect.x1 - mx - text_w
                else:
                    x = rect.x0 + (rect.width - text_w) / 2.0

                if vertical_pos == "top":
                    y = rect.y0 + my + eff_size
                else:
                    y = rect.y1 - my

                page.insert_text(
                    fitz.Point(x, y),
                    label,
                    fontname=eff_font,
                    fontsize=eff_size,
                    color=rgb,
                    overlay=True,
                )
                numbered_count += 1

            report_progress(progress_cb, 94, "Guardando PDF numerado...")
            with atomic_output_path(final_path, work_temp) as tmp_file:
                doc.save(str(tmp_file), garbage=3, deflate=True)
        finally:
            doc.close()

        output_bytes = final_path.stat().st_size
        report_progress(progress_cb, 100, "Numeración completada.")
        return ToolResult(
            output_paths=[final_path],
            output_dir=final_path.parent,
            input_bytes=info.size_bytes,
            output_bytes=output_bytes,
            summary=f"Se numeraron {numbered_count} página(s) (inicio: {start_num}).",
            details={
                "format_style": format_style,
                "vertical_pos": vertical_pos,
                "horizontal_pos": horizontal_pos,
                "start_number": start_num,
                "skip_first_page": skip_first_page,
                "pages_numbered": numbered_count,
            },
        )
    finally:
        if owns_temp:
            get_session_temp_manager().cleanup_dir(work_temp)
