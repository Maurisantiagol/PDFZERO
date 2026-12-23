"""Punto de entrada principal de LocalPDF (GUI y modo --smoke-test para verificación)."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

import fitz
from PIL import Image
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app import APP_NAME, __version__
from app.core.convert import extract_from_pdf, images_to_pdf, pdf_to_images
from app.core.edit import add_page_numbers, add_watermark
from app.core.optimize import compress_pdf, repair_pdf
from app.core.organize import merge_pdfs, organize_pdf, split_pdf
from app.core.security import clean_metadata, inspect_metadata, protect_pdf, unlock_pdf
from app.core.types import MergeInput, PageOperation
from app.ui.catalog import TOOLS
from app.ui.icons import render_svg_icon
from app.ui.main_window import MainWindow
from app.ui.theme import build_stylesheet
from app.utils.config import AppConfig
from app.utils.resources import get_app_icon_path
from app.utils.session_temp import get_session_temp_manager


def _run_smoke_test(report_path: Path | None) -> int:
    """Verifica arranque GUI, iconos, temas, 13 vistas y procesamiento real de PDFs/imágenes."""
    checks: dict[str, Any] = {}
    errors: list[str] = []

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)

    # 1. Estilos claro/oscuro
    try:
        light_qss = build_stylesheet("light")
        dark_qss = build_stylesheet("dark")
        assert len(light_qss) > 500 and len(dark_qss) > 500
        checks["themes_loaded"] = True
    except Exception as exc:
        checks["themes_loaded"] = False
        errors.append(f"themes: {exc}")

    # 2. Icono principal e iconos SVG de las 13 herramientas
    try:
        icon_file = get_app_icon_path()
        assert icon_file.exists(), f"Icono ausente: {icon_file}"
        app_icon = QIcon(str(icon_file))
        assert not app_icon.isNull(), "QIcon principal es nulo"
        for spec in TOOLS:
            ic = render_svg_icon(spec.icon_name, color=spec.accent_color, size=24)
            assert not ic.isNull(), f"Icono SVG nulo: {spec.icon_name}"
        checks["icons_loaded"] = len(TOOLS)
    except Exception as exc:
        checks["icons_loaded"] = False
        errors.append(f"icons: {exc}")

    # 3. Ventana principal y las 13 vistas
    try:
        with tempfile.TemporaryDirectory(prefix="localpdf_smoke_cfg_") as cfg_dir:
            cfg = AppConfig.load(Path(cfg_dir) / "config.json")
            win = MainWindow(config=cfg)
            for spec in TOOLS:
                win.open_tool(spec.id)
                app.processEvents()
            win.toggle_theme()
            app.processEvents()
            win.show_home()
            app.processEvents()
            win.close()
        checks["ui_views_initialized"] = len(TOOLS)
    except Exception as exc:
        checks["ui_views_initialized"] = False
        errors.append(f"ui_views: {exc}")

    # 4. Flujo real extremo a extremo de las 13 herramientas
    core_results: dict[str, bool] = {}
    with tempfile.TemporaryDirectory(prefix="localpdf_smoke_core_") as tmp_str:
        tmp = Path(tmp_str)
        try:
            # Generar PDFs e imagen de prueba
            img_path = tmp / "sample.png"
            img = Image.new("RGB", (640, 480), (40, 120, 210))
            img.save(img_path)

            pdf_a = tmp / "a.pdf"
            doc_a = fitz.open()
            for i in range(3):
                p = doc_a.new_page()
                p.insert_text((72, 72), f"Documento A pagina {i + 1}")
                if i == 0:
                    p.insert_image(fitz.Rect(72, 120, 360, 340), filename=str(img_path))
            doc_a.set_metadata({"title": "Smoke", "author": "LocalPDF"})
            doc_a.save(str(pdf_a))
            doc_a.close()

            pdf_b = tmp / "b.pdf"
            doc_b = fitz.open()
            p_b = doc_b.new_page()
            p_b.insert_text((72, 72), "Documento B pagina 1")
            doc_b.save(str(pdf_b))
            doc_b.close()

            merged = merge_pdfs([MergeInput(pdf_a), MergeInput(pdf_b)], tmp / "merged.pdf", add_bookmarks=True)
            core_results["merge"] = merged.output_paths[0].exists()

            split_res = split_pdf(merged.output_paths[0], tmp / "split", mode="range", page_range="1-2")
            core_results["split"] = len(split_res.output_paths) == 1

            org_res = organize_pdf(
                pdf_a, tmp / "org.pdf", [PageOperation(1, 90), PageOperation(0, 0)]
            )
            core_results["organize"] = org_res.output_paths[0].exists()

            comp_res = compress_pdf(pdf_a, tmp / "comp.pdf", level="recommended")
            core_results["compress"] = comp_res.output_paths[0].exists()

            damaged = tmp / "damaged.pdf"
            damaged.write_bytes(b"JUNK_HEADER\n" + pdf_b.read_bytes())
            rep_res = repair_pdf(damaged, tmp / "repaired.pdf")
            core_results["repair"] = rep_res.output_paths[0].exists()

            i2p = images_to_pdf([img_path], tmp / "from_img.pdf", page_size="A4")
            core_results["img_to_pdf"] = i2p.output_paths[0].exists()

            p2i = pdf_to_images(pdf_b, tmp / "p2i", image_format="png", dpi=96, export_zip=True)
            core_results["pdf_to_img"] = p2i.output_paths[0].exists() and p2i.output_paths[0].suffix == ".zip"

            ext_res = extract_from_pdf(pdf_a, tmp / "extract", extract_text=True, extract_images=True)
            core_results["extract"] = len(ext_res.output_paths) >= 1

            wm_res = add_watermark(pdf_b, tmp / "wm.pdf", mode="text", text="SMOKE", position="diagonal")
            core_results["watermark"] = wm_res.output_paths[0].exists()

            num_res = add_page_numbers(pdf_a, tmp / "num.pdf", format_style="slash", skip_first_page=True)
            core_results["numbers"] = num_res.output_paths[0].exists()

            prot_res = protect_pdf(pdf_b, tmp / "prot.pdf", user_password="smoke-pass-123")
            core_results["protect"] = prot_res.output_paths[0].exists()

            unl_res = unlock_pdf(prot_res.output_paths[0], tmp / "unl.pdf", password="smoke-pass-123")
            core_results["unlock"] = unl_res.output_paths[0].exists()

            clean_res = clean_metadata(pdf_a, tmp / "clean.pdf")
            after_meta = inspect_metadata(clean_res.output_paths[0])
            core_results["metadata"] = not after_meta.author and not after_meta.title
        except Exception as exc:
            errors.append(f"core: {exc}")

    checks["core_tools"] = core_results
    if len(core_results) != len(TOOLS) or not all(core_results.values()):
        errors.append("No todas las herramientas core superaron el smoke test.")

    # 5. Limpieza automática de temporales de sesión
    temp_mgr = get_session_temp_manager()
    session_dir = temp_mgr.session_dir
    temp_mgr.cleanup_all()
    checks["temp_cleaned"] = not session_dir.exists()
    if not checks["temp_cleaned"]:
        errors.append("El directorio temporal de sesión no se limpió correctamente.")

    passed = not errors
    report = {
        "app": APP_NAME,
        "version": __version__,
        "platform": sys.platform,
        "frozen": bool(getattr(sys, "frozen", False)),
        "passed": passed,
        "checks": checks,
        "errors": errors,
    }

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if passed else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} — Herramientas PDF 100% locales.")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Ejecuta una verificación automatizada de GUI, iconos, temas y herramientas.",
    )
    parser.add_argument(
        "--smoke-report",
        type=Path,
        default=None,
        help="Ruta opcional donde guardar el informe JSON del smoke test.",
    )
    args = parser.parse_args(argv)

    if args.smoke_test:
        return _run_smoke_test(args.smoke_report)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    icon_path = get_app_icon_path()
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    window = MainWindow()
    window.show()
    try:
        return app.exec()
    finally:
        get_session_temp_manager().cleanup_all()


if __name__ == "__main__":
    raise SystemExit(main())
