"""Vistas de la categoría Convertir: Imágenes a PDF, PDF a Imágenes y Extraer contenido."""

from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QLineEdit,
    QSpinBox,
)

from app.core.convert import extract_from_pdf, images_to_pdf, pdf_to_images
from app.core.exceptions import ProcessingError
from app.ui.catalog import ToolSpec
from app.ui.tools.base_tool_view import BaseToolView
from app.utils.config import AppConfig
from app.utils.files import build_output_path
from app.utils.presets import PAGE_SIZES_PT
from app.utils.validators import SUPPORTED_IMAGE_EXTENSIONS
from app.workers.task_runner import TaskManager


class ImagesToPDFView(BaseToolView):
    """Imágenes a PDF (JPG, PNG, WEBP, BMP)."""

    def __init__(self, spec: ToolSpec, config: AppConfig, task_manager: TaskManager, parent=None) -> None:
        super().__init__(
            spec,
            config,
            task_manager,
            multiple_files=True,
            allowed_extensions=SUPPORTED_IMAGE_EXTENSIONS,
            file_filter="Imágenes (*.jpg *.jpeg *.png *.webp *.bmp)",
            action_label="Crear PDF desde imágenes",
            allow_reorder=True,
            parent=parent,
        )

    def build_options(self) -> None:
        form = QFormLayout()
        self.output_name_edit = QLineEdit()
        self.output_name_edit.setPlaceholderText("Opcional (ej. mis_fotos)")
        form.addRow("Nombre del PDF:", self.output_name_edit)
        self.normal_options_layout.addLayout(form)

        assert self.advanced_panel is not None
        adv_form = QFormLayout()
        self.size_combo = QComboBox()
        self.size_combo.addItems(list(PAGE_SIZES_PT.keys()))

        self.orient_combo = QComboBox()
        self.orient_combo.addItem("Automática", "auto")
        self.orient_combo.addItem("Vertical", "portrait")
        self.orient_combo.addItem("Horizontal", "landscape")

        self.margin_spin = QDoubleSpinBox()
        self.margin_spin.setRange(0.0, 50.0)
        self.margin_spin.setValue(10.0)
        self.margin_spin.setSuffix(" mm")

        self.quality_spin = QSpinBox()
        self.quality_spin.setRange(30, 100)
        self.quality_spin.setValue(85)
        self.quality_spin.setSuffix(" %")

        adv_form.addRow("Tamaño de página:", self.size_combo)
        adv_form.addRow("Orientación:", self.orient_combo)
        adv_form.addRow("Márgenes:", self.margin_spin)
        adv_form.addRow("Calidad de imagen:", self.quality_spin)
        self.advanced_panel.content_layout.addLayout(adv_form)

    def build_task(self) -> tuple[Callable, str]:
        paths = self.drop_zone.get_paths()
        if not paths:
            raise ProcessingError("Agrega al menos una imagen (JPG, PNG, WEBP o BMP).")
        out_dir = self.resolve_output_dir(paths[0])
        custom = self.output_name_edit.text().strip()
        if custom:
            if not custom.lower().endswith(".pdf"):
                custom += ".pdf"
            out_path = out_dir / custom
        else:
            out_path = build_output_path(paths[0], "_imagenes", output_dir=out_dir, extension=".pdf")

        use_adv = self.is_advanced()
        page_size = self.size_combo.currentText() if use_adv else "A4"
        orient = str(self.orient_combo.currentData()) if use_adv else "auto"
        margin_mm = self.margin_spin.value() if use_adv else 10.0
        quality = self.quality_spin.value() if use_adv else 85

        def _run(progress_cb, cancel_check, temp_dir):
            return images_to_pdf(
                paths,
                out_path,
                page_size=page_size,
                orientation=orient,
                margin_mm=margin_mm,
                jpeg_quality=quality,
                temp_dir=temp_dir,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )

        return _run, "img2pdf"


class PDFToImagesView(BaseToolView):
    """PDF a Imágenes (PNG/JPG, DPI 72–300, rango y ZIP opcional)."""

    def __init__(self, spec: ToolSpec, config: AppConfig, task_manager: TaskManager, parent=None) -> None:
        super().__init__(
            spec,
            config,
            task_manager,
            multiple_files=False,
            action_label="Exportar páginas a imágenes",
            allow_reorder=False,
            parent=parent,
        )

    def build_options(self) -> None:
        form = QFormLayout()
        self.format_combo = QComboBox()
        self.format_combo.addItem("PNG (máxima nitidez)", "png")
        self.format_combo.addItem("JPG (menor peso)", "jpg")
        form.addRow("Formato de salida:", self.format_combo)
        self.normal_options_layout.addLayout(form)

        assert self.advanced_panel is not None
        adv_form = QFormLayout()
        self.dpi_spin = QSpinBox()
        self.dpi_spin.setRange(72, 300)
        self.dpi_spin.setValue(150)
        self.dpi_spin.setSuffix(" DPI")

        self.quality_spin = QSpinBox()
        self.quality_spin.setRange(30, 100)
        self.quality_spin.setValue(90)
        self.quality_spin.setSuffix(" %")

        self.range_edit = QLineEdit()
        self.range_edit.setPlaceholderText("Vacío = todas (ej. 1-3, 5)")

        self.zip_cb = QCheckBox("Comprimir todas las imágenes en un archivo .zip")

        adv_form.addRow("Resolución (DPI):", self.dpi_spin)
        adv_form.addRow("Calidad JPG:", self.quality_spin)
        adv_form.addRow("Rango de páginas:", self.range_edit)
        self.advanced_panel.content_layout.addLayout(adv_form)
        self.advanced_panel.content_layout.addWidget(self.zip_cb)

    def build_task(self) -> tuple[Callable, str]:
        paths = self.drop_zone.get_paths()
        if not paths:
            raise ProcessingError("Selecciona un archivo PDF para convertir a imágenes.")
        src = paths[0]
        out_dir = self.resolve_output_dir(src)
        fmt = str(self.format_combo.currentData())

        use_adv = self.is_advanced()
        dpi = self.dpi_spin.value() if use_adv else 150
        quality = self.quality_spin.value() if use_adv else 90
        page_range = self.range_edit.text().strip() if use_adv else ""
        export_zip = self.zip_cb.isChecked() if use_adv else False

        def _run(progress_cb, cancel_check, temp_dir):
            return pdf_to_images(
                src,
                out_dir,
                image_format=fmt,
                dpi=dpi,
                jpeg_quality=quality,
                page_range=page_range,
                export_zip=export_zip,
                temp_dir=temp_dir,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )

        return _run, "pdf2img"


class ExtractContentView(BaseToolView):
    """Extraer texto (.txt) e imágenes incrustadas a una carpeta."""

    def __init__(self, spec: ToolSpec, config: AppConfig, task_manager: TaskManager, parent=None) -> None:
        super().__init__(
            spec,
            config,
            task_manager,
            multiple_files=False,
            action_label="Extraer contenido",
            allow_reorder=False,
            parent=parent,
        )

    def build_options(self) -> None:
        self.extract_text_cb = QCheckBox("Extraer todo el texto en un archivo .txt (UTF-8)")
        self.extract_text_cb.setChecked(True)
        self.extract_images_cb = QCheckBox("Extraer todas las imágenes incrustadas a una carpeta")
        self.extract_images_cb.setChecked(True)
        self.normal_options_layout.addWidget(self.extract_text_cb)
        self.normal_options_layout.addWidget(self.extract_images_cb)

        assert self.advanced_panel is not None
        adv_form = QFormLayout()
        self.range_edit = QLineEdit()
        self.range_edit.setPlaceholderText("Vacío = todas las páginas (ej. 1-4)")
        self.headers_cb = QCheckBox("Incluir separador «=== Página N ===» en el texto")
        self.headers_cb.setChecked(True)
        adv_form.addRow("Rango de páginas:", self.range_edit)
        self.advanced_panel.content_layout.addLayout(adv_form)
        self.advanced_panel.content_layout.addWidget(self.headers_cb)

    def build_task(self) -> tuple[Callable, str]:
        paths = self.drop_zone.get_paths()
        if not paths:
            raise ProcessingError("Selecciona un archivo PDF para extraer su contenido.")
        src = paths[0]
        out_dir = self.resolve_output_dir(src)
        ext_txt = self.extract_text_cb.isChecked()
        ext_img = self.extract_images_cb.isChecked()
        use_adv = self.is_advanced()
        page_range = self.range_edit.text().strip() if use_adv else ""
        headers = self.headers_cb.isChecked() if use_adv else True

        def _run(progress_cb, cancel_check, temp_dir):
            return extract_from_pdf(
                src,
                out_dir,
                extract_text=ext_txt,
                extract_images=ext_img,
                page_range=page_range,
                include_page_headers=headers,
                temp_dir=temp_dir,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )

        return _run, "extract"
