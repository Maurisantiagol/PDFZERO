"""Iconos vectoriales SVG integrados en el paquete para toda la interfaz."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

SVG_ICONS: dict[str, str] = {
    "home": '<path d="M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1v-9.5z" fill="none" stroke="{c}" stroke-width="1.9" stroke-linejoin="round"/>',
    "search": '<circle cx="11" cy="11" r="7" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M20 20l-4.2-4.2" stroke="{c}" stroke-width="1.9" stroke-linecap="round"/>',
    "clock": '<circle cx="12" cy="12" r="9" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M12 7v5l3.5 2" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "sun": '<circle cx="12" cy="12" r="4" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" stroke="{c}" stroke-width="1.9" stroke-linecap="round"/>',
    "moon": '<path d="M21 12.79A9 9 0 1 1 11.21 3a7 7 0 0 0 9.79 9.79z" fill="none" stroke="{c}" stroke-width="1.9" stroke-linejoin="round"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z" fill="none" stroke="{c}" stroke-width="1.9" stroke-linejoin="round"/>',
    "upload": '<path d="M12 16V4m0 0l-4 4m4-4l4 4M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "arrow_left": '<path d="M19 12H5m0 0l6-6m-6 6l6 6" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "arrow_up": '<path d="M12 19V5m0 0l-5 5m5-5l5 5" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "arrow_down": '<path d="M12 5v14m0 0l-5-5m5 5l5-5" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "trash": '<path d="M4 7h16M9 7V4h6v3M6 7l1 13a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1l1-13M10 11v6M14 11v6" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "check": '<path d="M5 12l5 5L20 7" fill="none" stroke="{c}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
    "check_circle": '<circle cx="12" cy="12" r="9" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M8 12.5l2.7 2.7L16 9.5" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
    "alert": '<path d="M12 9v4m0 4h.01M10.3 3.9L2.2 18a2 2 0 0 0 1.7 3h16.2a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "chevron_down": '<path d="M6 9l6 6 6-6" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "chevron_right": '<path d="M9 6l6 6-6 6" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "settings": '<circle cx="12" cy="12" r="3" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.01a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.01a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" fill="none" stroke="{c}" stroke-width="1.6"/>',
    "rotate_right": '<path d="M21 12a9 9 0 1 1-3-6.7L21 8m0 0V3m0 5h-5" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "rotate_left": '<path d="M3 12a9 9 0 1 0 3-6.7L3 8m0 0V3m0 5h5" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    # Herramientas (13 iconos diferenciados)
    "merge": '<path d="M6 4v10a2 2 0 0 0 2 2h4m6-12v6a2 2 0 0 1-2 2h-4m0 0v8m0 0l-3-3m3 3l3-3" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "split": '<path d="M12 4v6m0 0L6 16m6-6l6 6M6 16v4m0 0H4m2 0h2m10-4v4m0 0h-2m2 0h2" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "organize": '<rect x="3" y="3" width="7" height="7" rx="1.5" fill="none" stroke="{c}" stroke-width="1.9"/><rect x="14" y="3" width="7" height="7" rx="1.5" fill="none" stroke="{c}" stroke-width="1.9"/><rect x="3" y="14" width="7" height="7" rx="1.5" fill="none" stroke="{c}" stroke-width="1.9"/><rect x="14" y="14" width="7" height="7" rx="1.5" fill="none" stroke="{c}" stroke-width="1.9"/>',
    "compress": '<path d="M4 14h6v6m0-6l-7 7M20 10h-6V4m0 6l7-7M14 14h6v6m-6-6l7 7M10 10H4V4m6 6L3 3" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    "repair": '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4l-5.6 5.6a2 2 0 1 0 2.8 2.8l5.6-5.6a4 4 0 0 0 5.4-5.4l-2.3 2.3-2.8-2.8 2.3-2.3z" fill="none" stroke="{c}" stroke-width="1.9" stroke-linejoin="round"/>',
    "img_to_pdf": '<rect x="3" y="4" width="14" height="12" rx="2" fill="none" stroke="{c}" stroke-width="1.9"/><circle cx="7.5" cy="8.5" r="1.4" fill="{c}"/><path d="M4 14l3.5-3.5 3 3 2.5-2.5L16 14M13 20h7a1 1 0 0 0 1-1v-7" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    "pdf_to_img": '<path d="M7 3h7l4 4v9a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M9 12l2 2 3-3 2 2M18 11v8a2 2 0 0 1-2 2H8" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    "extract": '<path d="M6 3h9l4 4v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M8 9h7M8 13h7M8 17h4" stroke="{c}" stroke-width="1.9" stroke-linecap="round"/>',
    "watermark": '<path d="M12 3l8 9-8 9-8-9 8-9z" fill="none" stroke="{c}" stroke-width="1.9" stroke-linejoin="round"/><path d="M8 12h8M12 8v8" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>',
    "numbers": '<path d="M5 4h11l3 3v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1z" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M9 15h6M10 10l2-1.5V15" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "protect": '<rect x="5" y="11" width="14" height="10" rx="2" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M8 11V8a4 4 0 1 1 8 0v3" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round"/><circle cx="12" cy="16" r="1.3" fill="{c}"/>',
    "unlock": '<rect x="5" y="11" width="14" height="10" rx="2" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M8 11V8a4 4 0 0 1 7.6-1.6" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round"/><circle cx="12" cy="16" r="1.3" fill="{c}"/>',
    "metadata": '<path d="M12 3l8 3.5V12c0 4.8-3.4 8-8 9.5C7.4 20 4 16.8 4 12V6.5L12 3z" fill="none" stroke="{c}" stroke-width="1.9" stroke-linejoin="round"/><path d="M9 12l6-3M9 12l6 3M9.5 9.5L14.5 14.5" stroke="{c}" stroke-width="1.7" stroke-linecap="round"/>',
    "shield": '<path d="M12 3l8 3.5V12c0 4.8-3.4 8-8 9.5C7.4 20 4 16.8 4 12V6.5L12 3z" fill="none" stroke="{c}" stroke-width="1.9" stroke-linejoin="round"/><path d="M8.5 12l2.3 2.3 4.7-4.6" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18" stroke="{c}" stroke-width="2" stroke-linecap="round"/>',
    "restore": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8m0-5v5h5" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "file_pdf": '<path d="M6 2h9l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M14 2v6h6M8 14h8M8 18h5" stroke="{c}" stroke-width="1.7" stroke-linecap="round"/>',
}


def render_svg_pixmap(name: str, color: str = "#374151", size: int = 24) -> QPixmap:
    """Renderiza un icono SVG a QPixmap con soporte HiDPI."""
    body = SVG_ICONS.get(name, SVG_ICONS["file_pdf"]).format(c=color)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="{size}" height="{size}">{body}</svg>'
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pixmap


def render_svg_icon(name: str, color: str = "#374151", size: int = 24) -> QIcon:
    """Devuelve un QIcon construido a partir del SVG integrado."""
    return QIcon(render_svg_pixmap(name, color=color, size=size))
