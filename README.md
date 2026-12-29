# PDFZERO

Aplicación nativa de escritorio para Windows que reúne **13 herramientas PDF esenciales** con procesamiento **100% local**, interfaz moderna en español (tema claro/oscuro) y modos **Normal** y **Avanzado**.

---

## Ubicación de `PDFZERO.exe`

- **Compilación local en Windows:** `dist\PDFZERO.exe` (y copia automática en `%USERPROFILE%\Downloads\PDFZERO.exe` al ejecutar `build_exe.bat` fuera de CI).
- **Compilación automatizada (GitHub Actions / Releases):** descarga el artefacto `PDFZERO-Windows` en la pestaña **Actions** o desde la sección **Releases** del repositorio (los binarios `.exe` no se versionan dentro del historial de Git).

---

## Cómo ejecutar desde código y recompilar

### Requisitos
- Windows 10/11 (64 bits)
- Python 3.12

### Recompilar `PDFZERO.exe` en un paso
```bat
build_exe.bat
```
El script realiza automáticamente:
1. Creación/activación de `.venv` e instalación de `requirements.txt`.
2. Verificación del icono multi-resolución `assets\icons\pdfzero.ico`.
3. Ejecución completa de pruebas con `pytest`.
4. Compilación de archivo único (`--onefile --windowed`) mediante `PyInstaller PDFZERO.spec`.
5. Prueba de humo del ejecutable real (`dist\PDFZERO.exe --smoke-test --smoke-report build\smoke_report.json`).
6. Copia automática de `PDFZERO.exe` a `%USERPROFILE%\Downloads\PDFZERO.exe` cuando se ejecuta localmente en Windows.

### Ejecutar desde código fuente
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m app.main
```

### Ejecutar pruebas automatizadas
```bash
QT_QPA_PLATFORM=offscreen pytest -v
```

---

## Resumen de herramientas

| Categoría | Herramienta | Modo Normal | Modo Avanzado |
| :--- | :--- | :--- | :--- |
| **Organizar** | **Unir PDF** | Arrastrar para reordenar | Marcadores automáticos y rangos por PDF |
| **Organizar** | **Dividir PDF** | Rango o archivos individuales | Cada N páginas, múltiples rangos y prefijo |
| **Organizar** | **Organizar páginas** | Miniaturas reales: rotar (90°/180°/270°), eliminar, reordenar y extraer | Selección múltiple y extracción directa |
| **Optimizar** | **Comprimir PDF** | 3 presets (Baja, Recomendada, Extrema) con comparativa Antes/Después | DPI máximo, calidad JPEG, escala de grises, `garbage=4`, lotes |
| **Optimizar** | **Reparar PDF** | Reescritura limpia y recuperación automática | — |
| **Convertir** | **Imágenes a PDF** | JPG, PNG, WEBP, BMP reordenables | Tamaño (A4, Carta, Ajustar), orientación, márgenes y calidad |
| **Convertir** | **PDF a Imágenes** | Exportar a PNG o JPG | DPI (72–300), calidad, rango y empaquetado `.zip` |
| **Convertir** | **Extraer texto e imágenes** | Guardar `.txt` e imágenes incrustadas | Rango de páginas y separadores por página |
| **Editar y marcar** | **Marca de agua** | Texto o imagen con 6 posiciones rápidas | Opacidad, ángulo, tamaño, capa (encima/detrás), color y rango |
| **Editar y marcar** | **Numeración de páginas** | Formato (`1`, `1 / N`, completo), encabezado o pie | Número inicial, omitir portada, márgenes, fuente, tamaño y color |
| **Seguridad** | **Proteger PDF** | Cifrado AES-256 con contraseña de apertura | Contraseña de propietario y permisos (imprimir, copiar, editar) |
| **Seguridad** | **Desbloquear PDF** | Quita contraseña y restricciones con clave válida | — |
| **Seguridad** | **Limpiar metadatos** | Muestra metadatos actuales (incluye XMP) y los borra | — |

---

## Seguridad y flujo de Git

- **Privacidad total:** sin conexión a servidores externos, validación real de firmas mágicas (`%PDF-`, JPG, PNG, WEBP, BMP), escritura atómica sin sobrescribir originales y limpieza automática de temporales por sesión.
- **Auditoría previa a commit/push:** el repositorio incluye `scripts/security_audit.py` y un hook local `pre-commit` que bloquea secretos, credenciales, temporales (`build/`, `dist/`, `.venv/`), PDFs/imágenes sueltos y binarios pesados.
  ```bash
  python scripts/security_audit.py --all-tracked
  ```
- **Reglas de fin de línea:** `.gitattributes` aplica `CRLF` para `.bat`/`.cmd`/`.ps1` y `LF` para código fuente y configuración.
