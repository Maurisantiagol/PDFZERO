"""Catálogo ordenado de categorías y herramientas de LocalPDF."""

from __future__ import annotations

from dataclasses import dataclass

CATEGORIES: list[str] = [
    "Organizar",
    "Optimizar",
    "Convertir",
    "Editar y marcar",
    "Seguridad",
]


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """Metadatos visuales y de búsqueda para cada herramienta."""

    id: str
    name: str
    category: str
    short_desc: str
    icon_name: str
    accent_color: str
    keywords: tuple[str, ...]


TOOLS: list[ToolSpec] = [
    ToolSpec(
        id="merge",
        name="Unir PDF",
        category="Organizar",
        short_desc="Combina varios PDF en un solo archivo en el orden que elijas.",
        icon_name="merge",
        accent_color="#DC2626",
        keywords=("unir", "combinar", "juntar", "merge", "marcadores", "rangos"),
    ),
    ToolSpec(
        id="split",
        name="Dividir PDF",
        category="Organizar",
        short_desc="Extrae rangos o separa un documento en varios archivos.",
        icon_name="split",
        accent_color="#EA580C",
        keywords=("dividir", "separar", "extraer", "split", "rangos", "cada n"),
    ),
    ToolSpec(
        id="organize",
        name="Organizar páginas",
        category="Organizar",
        short_desc="Visualiza miniaturas para rotar, eliminar, reordenar o extraer.",
        icon_name="organize",
        accent_color="#D97706",
        keywords=("organizar", "rotar", "girar", "eliminar", "reordenar", "miniaturas"),
    ),
    ToolSpec(
        id="compress",
        name="Comprimir PDF",
        category="Optimizar",
        short_desc="Reduce el peso del archivo con 3 niveles o ajustes avanzados.",
        icon_name="compress",
        accent_color="#16A34A",
        keywords=("comprimir", "reducir", "peso", "optimizar", "dpi", "escala de grises"),
    ),
    ToolSpec(
        id="repair",
        name="Reparar PDF",
        category="Optimizar",
        short_desc="Reescribe la estructura interna para recuperar archivos dañados.",
        icon_name="repair",
        accent_color="#059669",
        keywords=("reparar", "recuperar", "corrupto", "dañado", "arreglar"),
    ),
    ToolSpec(
        id="img_to_pdf",
        name="Imágenes a PDF",
        category="Convertir",
        short_desc="Convierte JPG, PNG, WEBP o BMP en un documento PDF limpio.",
        icon_name="img_to_pdf",
        accent_color="#2563EB",
        keywords=("imagenes", "jpg", "png", "webp", "bmp", "fotos", "convertir"),
    ),
    ToolSpec(
        id="pdf_to_img",
        name="PDF a Imágenes",
        category="Convertir",
        short_desc="Exporta cada página como imagen PNG o JPG, o en archivo ZIP.",
        icon_name="pdf_to_img",
        accent_color="#0284C7",
        keywords=("pdf a imagen", "png", "jpg", "zip", "exportar", "dpi"),
    ),
    ToolSpec(
        id="extract",
        name="Extraer texto e imágenes",
        category="Convertir",
        short_desc="Guarda el texto en .txt y extrae las imágenes incrustadas.",
        icon_name="extract",
        accent_color="#0891B2",
        keywords=("extraer", "texto", "txt", "imagenes incrustadas", "contenido"),
    ),
    ToolSpec(
        id="watermark",
        name="Marca de agua",
        category="Editar y marcar",
        short_desc="Añade texto o logotipo con opacidad, ángulo y capa elegibles.",
        icon_name="watermark",
        accent_color="#7C3AED",
        keywords=("marca de agua", "watermark", "sello", "logo", "confidencial"),
    ),
    ToolSpec(
        id="numbers",
        name="Numeración de páginas",
        category="Editar y marcar",
        short_desc="Inserta números de página en encabezado o pie con estilo propio.",
        icon_name="numbers",
        accent_color="#9333EA",
        keywords=("numerar", "numeros", "paginacion", "pie", "encabezado", "portada"),
    ),
    ToolSpec(
        id="protect",
        name="Proteger PDF",
        category="Seguridad",
        short_desc="Cifra con AES-256, contraseña de apertura y permisos granulares.",
        icon_name="protect",
        accent_color="#BE123C",
        keywords=("proteger", "cifrar", "aes", "contraseña", "clave", "permisos", "seguridad"),
    ),
    ToolSpec(
        id="unlock",
        name="Desbloquear PDF",
        category="Seguridad",
        short_desc="Elimina la contraseña y restricciones con tu clave válida.",
        icon_name="unlock",
        accent_color="#E11D48",
        keywords=("desbloquear", "quitar contraseña", "unlock", "restricciones"),
    ),
    ToolSpec(
        id="metadata",
        name="Limpiar metadatos",
        category="Seguridad",
        short_desc="Inspecciona autor, título y fechas, y bórralos por completo.",
        icon_name="metadata",
        accent_color="#475569",
        keywords=("metadatos", "limpiar", "privacidad", "autor", "titulo", "xmp"),
    ),
]

TOOL_MAP: dict[str, ToolSpec] = {t.id: t for t in TOOLS}


def filter_tools(query: str) -> list[ToolSpec]:
    """Filtra herramientas por nombre, categoría, descripción o palabras clave."""
    cleaned = (query or "").strip().lower()
    if not cleaned:
        return list(TOOLS)
    result: list[ToolSpec] = []
    for tool in TOOLS:
        haystack = " ".join(
            [tool.name, tool.category, tool.short_desc, *tool.keywords]
        ).lower()
        if cleaned in haystack:
            result.append(tool)
    return result
