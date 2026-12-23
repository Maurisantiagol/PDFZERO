"""Parser estricto de rangos de páginas (base 1 -> índices base 0)."""

from __future__ import annotations

import re

from .exceptions import PageRangeError

_RANGE_RE = re.compile(r"^(\d+)\s*-\s*(\d+)$")
_SINGLE_RE = re.compile(r"^(\d+)$")


def parse_page_range(
    spec: str,
    total_pages: int,
    *,
    deduplicate: bool = False,
) -> list[int]:
    """Convierte una expresión como '1-3, 5, 8-10' en índices base 0.

    Si `spec` está vacío o solo contiene espacios, devuelve todas las páginas.
    """
    if total_pages <= 0:
        raise PageRangeError("El documento no contiene páginas válidas.")

    cleaned = (spec or "").strip()
    if not cleaned:
        return list(range(total_pages))

    parts = [part.strip() for part in cleaned.split(",")]
    result: list[int] = []
    seen: set[int] = set()

    for part in parts:
        if not part:
            raise PageRangeError(
                f"Expresión de rango inválida: «{spec}». Revisa que no haya comas repetidas."
            )

        single_match = _SINGLE_RE.match(part)
        if single_match:
            page_num = int(single_match.group(1))
            if page_num < 1 or page_num > total_pages:
                raise PageRangeError(
                    f"La página {page_num} está fuera del documento (1–{total_pages})."
                )
            idx = page_num - 1
            if not deduplicate or idx not in seen:
                result.append(idx)
                seen.add(idx)
            continue

        range_match = _RANGE_RE.match(part)
        if range_match:
            start = int(range_match.group(1))
            end = int(range_match.group(2))
            if start < 1 or end < 1 or start > total_pages or end > total_pages:
                raise PageRangeError(
                    f"El rango «{part}» está fuera del documento (1–{total_pages})."
                )
            if start > end:
                raise PageRangeError(
                    f"El rango «{part}» es inválido: la página inicial es mayor que la final."
                )
            for page_num in range(start, end + 1):
                idx = page_num - 1
                if not deduplicate or idx not in seen:
                    result.append(idx)
                    seen.add(idx)
            continue

        raise PageRangeError(
            f"No se pudo entender el segmento «{part}». Usa un formato como «1-3, 5, 8-10»."
        )

    if not result:
        raise PageRangeError("El rango especificado no seleccionó ninguna página.")
    return result


def parse_multi_ranges(spec: str, total_pages: int) -> list[list[int]]:
    """Separa múltiples grupos de rangos por ';' o salto de línea."""
    cleaned = (spec or "").strip()
    if not cleaned:
        raise PageRangeError("Debes indicar al menos un rango (ejemplo: «1-2; 3-5; 6»).")

    raw_groups = [g.strip() for g in re.split(r"[;\n]+", cleaned) if g.strip()]
    if not raw_groups:
        raise PageRangeError("Debes indicar al menos un rango válido.")

    return [parse_page_range(group, total_pages) for group in raw_groups]
