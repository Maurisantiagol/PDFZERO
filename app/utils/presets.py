"""Presets recomendados en español para el Modo Normal y opciones comunes."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CompressionPreset:
    """Nivel de compresión preconfigurado."""

    key: str
    label: str
    description: str
    max_dpi: int
    jpeg_quality: int
    grayscale: bool = False
    garbage: int = 4
    deflate: bool = True


COMPRESSION_PRESETS: dict[str, CompressionPreset] = {
    "low": CompressionPreset(
        key="low",
        label="Baja",
        description="Máxima calidad visual, reducción ligera de peso.",
        max_dpi=220,
        jpeg_quality=85,
    ),
    "recommended": CompressionPreset(
        key="recommended",
        label="Recomendada",
        description="Equilibrio ideal entre nitidez y tamaño reducido.",
        max_dpi=150,
        jpeg_quality=72,
    ),
    "extreme": CompressionPreset(
        key="extreme",
        label="Extrema",
        description="Archivo lo más liviano posible, ideal para correo o web.",
        max_dpi=96,
        jpeg_quality=50,
    ),
}

# Tamaños de página estándar en puntos PostScript (1 pulgada = 72 pt)
PAGE_SIZES_PT: dict[str, tuple[float, float] | None] = {
    "A4": (595.276, 841.89),
    "Carta": (612.0, 792.0),
    "Ajustar a imagen": None,
}

WATERMARK_POSITIONS: list[tuple[str, str]] = [
    ("diagonal", "Diagonal"),
    ("center", "Centro"),
    ("top_left", "Superior izq."),
    ("top_right", "Superior der."),
    ("bottom_left", "Inferior izq."),
    ("bottom_right", "Inferior der."),
]

NUMBER_FORMATS: list[tuple[str, str]] = [
    ("simple", "Simple (1, 2, 3)"),
    ("slash", "Con total (1 / N)"),
    ("full", "Completo (Página 1 de N)"),
]

FONT_OPTIONS: list[tuple[str, str]] = [
    ("helv", "Helvetica (Sans-serif)"),
    ("tiro", "Times Roman (Serif)"),
    ("cour", "Courier (Monoespaciada)"),
]
