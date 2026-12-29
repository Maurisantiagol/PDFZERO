# Registro de cambios (CHANGELOG)

## v1.0.0 — 2026-12-22

### Novedades principales
- Aplicación nativa de escritorio para Windows (**PySide6 / Qt 6**, **PyMuPDF**, **Pillow**) empaquetada en un único ejecutable (`PDFZERO.exe`), 100% local y sin telemetría.
- Interfaz moderna en español con barra lateral izquierda, buscador instantáneo, sección de **Recientes**, 5 categorías ordenadas y cambio entre tema **claro** y **oscuro**.
- Flujo de trabajo uniforme en 3 pasos con **Modo Normal** (1 clic, activo por defecto) y **Modo Avanzado** desplegable por herramienta.
- **13 herramientas completas:**
  1. Unir PDF (reordenamiento visual, marcadores y rangos por archivo).
  2. Dividir PDF (rango, individuales, cada N páginas, múltiples rangos y prefijo).
  3. Organizar páginas (cuadrícula de miniaturas para rotar 90°/180°/270°, eliminar, reordenar y extraer).
  4. Comprimir PDF (Baja, Recomendada, Extrema + DPI, calidad JPEG, escala de grises, optimización estructural y lotes).
  5. Reparar PDF (reescritura limpia y rescate de documentos dañados).
  6. Imágenes a PDF (JPG, PNG, WEBP, BMP con tamaño, orientación, márgenes y calidad).
  7. PDF a Imágenes (PNG/JPG, 72–300 DPI, rango y ZIP opcional).
  8. Extraer texto e imágenes (`.txt` UTF-8 y carpeta de imágenes incrustadas).
  9. Marca de agua (texto o imagen, posiciones rápidas, opacidad, ángulo, capa y rango).
  10. Numeración de páginas (formato simple/`1 / N`/completo, encabezado/pie, inicio, omitir portada, márgenes, fuente y color).
  11. Proteger PDF (cifrado AES-256, contraseña de propietario y permisos granulares).
  12. Desbloquear PDF (eliminación de contraseña y restricciones con clave válida).
  13. Limpiar metadatos (inspección y borrado total de metadatos estándar y XML/XMP).
- Validación real de firmas (`%PDF-` y formatos de imagen), escritura atómica sin sobrescribir originales y limpieza automática de temporales por sesión.
- Suite automatizada en `pytest`, script reproducible `build_exe.bat`, workflow de compilación en Windows y auditoría de seguridad previa a commit/push.

### Correcciones y mejoras de UX (Organizar páginas)
- Corregido el fallo que dejaba espacios vacíos grandes al soltar páginas al final (`Movement.Static` en lugar de `Movement.Snap`).
- Línea vertical de inserción visible entre cualquier par de páginas (y pegada tras la última página al arrastrar al espacio vacío).
- Zonas de color interactivas **Enviar al inicio** (azul) y **Enviar al final** (verde) que admiten soltar páginas o hacer clic sobre ellas.
- Indicador de nueva posición (`#N • Pág. M`) cuando una hoja cambia de lugar.

