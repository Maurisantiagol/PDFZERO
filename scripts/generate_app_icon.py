#!/usr/bin/env python3
"""Genera el emblema vectorial e iconos (SVG, PNG y ICO multi-resolución) de LocalPDF."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parent.parent
ICONS_DIR = REPO_ROOT / "assets" / "icons"

SVG_CONTENT = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#F44336"/>
      <stop offset="100%" stop-color="#B71C1C"/>
    </linearGradient>
    <linearGradient id="fold" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FFCDD2"/>
      <stop offset="100%" stop-color="#EF9A9A"/>
    </linearGradient>
  </defs>
  <rect x="16" y="16" width="224" height="224" rx="52" fill="url(#bg)"/>
  <path d="M76 52 H152 L192 92 V196 A16 16 0 0 1 176 212 H76 A16 16 0 0 1 60 196 V68 A16 16 0 0 1 76 52 Z" fill="#FFFFFF"/>
  <path d="M152 52 V84 A8 8 0 0 0 160 92 H192 Z" fill="url(#fold)"/>
  <rect x="80" y="114" width="96" height="36" rx="8" fill="#D32F2F"/>
  <text x="128" y="139" font-family="Arial, Helvetica, sans-serif" font-size="22" font-weight="bold" fill="#FFFFFF" text-anchor="middle" letter-spacing="1.5">PDF</text>
  <rect x="80" y="166" width="76" height="9" rx="4.5" fill="#E0E0E0"/>
  <rect x="80" y="184" width="52" height="9" rx="4.5" fill="#EEEEEE"/>
  <circle cx="176" cy="184" r="22" fill="#1E293B" stroke="#FFFFFF" stroke-width="5"/>
  <path d="M167 184 L173 190 L186 177" fill="none" stroke="#4ADE80" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def _draw_icon(size: int = 1024) -> Image.Image:
    """Dibuja el icono en alta resolución con antialiasing mediante supermuestreo."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    s = size / 256.0

    # Fondo redondeado con degradado vertical-diagonal simulado
    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle(
        [16 * s, 16 * s, 240 * s, 240 * s],
        radius=52 * s,
        fill=255,
    )
    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    grad_draw = ImageDraw.Draw(grad)
    top_rgb = (244, 67, 54)
    bot_rgb = (183, 28, 28)
    for y in range(int(16 * s), int(240 * s)):
        t = (y - 16 * s) / (224 * s)
        r = int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * t)
        g = int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * t)
        b = int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * t)
        grad_draw.line([(0, y), (size, y)], fill=(r, g, b, 255))
    img.paste(grad, (0, 0), mask)

    # Sombra sutil del documento
    shadow = [64 * s, 58 * s, 196 * s, 218 * s]
    draw.rounded_rectangle(shadow, radius=16 * s, fill=(110, 14, 14, 90))

    # Hoja blanca con esquina superior derecha doblada
    doc_poly = [
        (76 * s, 52 * s),
        (152 * s, 52 * s),
        (192 * s, 92 * s),
        (192 * s, 196 * s),
        (176 * s, 212 * s),
        (76 * s, 212 * s),
        (60 * s, 196 * s),
        (60 * s, 68 * s),
    ]
    draw.polygon(doc_poly, fill=(255, 255, 255, 255))
    # Esquinas redondeadas limpias del documento
    draw.ellipse([60 * s, 52 * s, 92 * s, 84 * s], fill=(255, 255, 255, 255))
    draw.ellipse([160 * s, 180 * s, 192 * s, 212 * s], fill=(255, 255, 255, 255))
    draw.ellipse([60 * s, 180 * s, 92 * s, 212 * s], fill=(255, 255, 255, 255))

    # Doblez de esquina
    fold_poly = [
        (152 * s, 52 * s),
        (192 * s, 92 * s),
        (152 * s, 92 * s),
    ]
    draw.polygon(fold_poly, fill=(248, 187, 192, 255))

    # Franja roja "PDF"
    draw.rounded_rectangle(
        [78 * s, 112 * s, 174 * s, 152 * s],
        radius=9 * s,
        fill=(211, 47, 47, 255),
    )

    # Trazos vectoriales nítidos para las letras "PDF" (sin depender de fuentes del SO)
    white = (255, 255, 255, 255)
    stroke = max(1, int(5.2 * s))
    # P
    draw.line([(97 * s, 121 * s), (97 * s, 143 * s)], fill=white, width=stroke)
    draw.arc([94 * s, 121 * s, 113 * s, 134 * s], start=270, end=90, fill=white, width=stroke)
    draw.line([(97 * s, 121 * s), (105 * s, 121 * s)], fill=white, width=stroke)
    draw.line([(97 * s, 134 * s), (105 * s, 134 * s)], fill=white, width=stroke)
    # D
    draw.line([(122 * s, 121 * s), (122 * s, 143 * s)], fill=white, width=stroke)
    draw.arc([114 * s, 121 * s, 138 * s, 143 * s], start=270, end=90, fill=white, width=stroke)
    draw.line([(122 * s, 121 * s), (126 * s, 121 * s)], fill=white, width=stroke)
    draw.line([(122 * s, 143 * s), (126 * s, 143 * s)], fill=white, width=stroke)
    # F
    draw.line([(146 * s, 121 * s), (146 * s, 143 * s)], fill=white, width=stroke)
    draw.line([(145 * s, 121 * s), (160 * s, 121 * s)], fill=white, width=stroke)
    draw.line([(145 * s, 132 * s), (156 * s, 132 * s)], fill=white, width=stroke)

    # Líneas decorativas de contenido
    draw.rounded_rectangle([78 * s, 166 * s, 152 * s, 175 * s], radius=4 * s, fill=(218, 224, 232, 255))
    draw.rounded_rectangle([78 * s, 184 * s, 130 * s, 193 * s], radius=4 * s, fill=(232, 236, 241, 255))

    # Sello local (escudo circular con paloma verde)
    cx, cy, r = 176 * s, 184 * s, 26 * s
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 255))
    r_inner = 21 * s
    draw.ellipse([cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner], fill=(30, 41, 59, 255))
    draw.line(
        [(166 * s, 184 * s), (173 * s, 191 * s), (187 * s, 177 * s)],
        fill=(74, 222, 128, 255),
        width=max(2, int(5.5 * s)),
        joint="curve",
    )

    return img


def main() -> None:
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    svg_path = ICONS_DIR / "localpdf.svg"
    png_path = ICONS_DIR / "localpdf.png"
    ico_path = ICONS_DIR / "localpdf.ico"

    svg_path.write_text(SVG_CONTENT, encoding="utf-8")

    master = _draw_icon(1024)
    png_256 = master.resize((256, 256), Image.Resampling.LANCZOS)
    png_256.save(png_path, format="PNG")

    ico_sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    master.save(ico_path, format="ICO", sizes=ico_sizes)

    print(f"Iconos generados:\n  - {svg_path}\n  - {png_path}\n  - {ico_path}")


if __name__ == "__main__":
    main()
