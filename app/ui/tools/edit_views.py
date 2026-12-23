"""Vistas de la categoría Editar y marcar: Marca de agua y Numeración de páginas."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QSlider,
    QSpinBox,
)
from PySide6.QtCore import Qt

from app.core.edit import add_page_numbers, add_watermark
from app.core.exceptions import ProcessingError
from app.ui.catalog import ToolSpec
from app.ui.tools.base_tool_view import BaseToolView
from app.utils.config import AppConfig
from app.utils.files import build_output_path
from app.utils.presets import FONT_OPTIONS, NUMBER_FORMATS, WATERMARK_POSITIONS
from app.workers.task_runner import TaskManager


class WatermarkView(BaseToolView):
    """Marca de agua de texto o imagen con posiciones rápidas y capa configurable."""

    def __init__(self, spec: ToolSpec, config: AppConfig, task_manager: TaskManager, parent=None) -> None:
        self._color_hex = "#6B7280"
        super().__init__(
            spec,
            config,
            task_manager,
            multiple_files=False,
            action_label="Aplicar marca de agua",
            allow_reorder=False,
            parent=parent,
        )

    def build_options(self) -> None:
        mode_row = QHBoxLayout()
        self.rb_text = QRadioButton("Marca de texto")
        self.rb_image = QRadioButton("Marca de imagen")
        self.rb_text.setChecked(True)
        self.rb_text.toggled.connect(self._toggle_mode)
        mode_row.addWidget(self.rb_text)
        mode_row.addWidget(self.rb_image)
        mode_row.addStretch(1)
        self.normal_options_layout.addLayout(mode_row)

        form = QFormLayout()
        self.text_edit = QLineEdit("CONFIDENCIAL")
        form.addRow("Texto:", self.text_edit)

        img_row = QHBoxLayout()
        self.img_path_edit = QLineEdit()
        self.img_path_edit.setPlaceholderText("Selecciona un logotipo o imagen (PNG/JPG/WEBP/BMP)")
        self.img_browse_btn = QPushButton("Elegir imagen...")
        self.img_browse_btn.setObjectName("SecondaryButton")
        self.img_browse_btn.clicked.connect(self._pick_image)
        img_row.addWidget(self.img_path_edit, 1)
        img_row.addWidget(self.img_browse_btn)
        form.addRow("Imagen:", img_row)

        self.pos_combo = QComboBox()
        for key, label in WATERMARK_POSITIONS:
            self.pos_combo.addItem(label, key)
        form.addRow("Posición:", self.pos_combo)
        self.normal_options_layout.addLayout(form)

        assert self.advanced_panel is not None
        adv_form = QFormLayout()

        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(5, 100)
        self.opacity_slider.setValue(30)

        self.angle_spin = QDoubleSpinBox()
        self.angle_spin.setRange(-180.0, 180.0)
        self.angle_spin.setValue(45.0)
        self.angle_spin.setSuffix("°")

        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(8, 180)
        self.font_size_spin.setValue(48)
        self.font_size_spin.setSuffix(" pt")

        self.scale_spin = QSpinBox()
        self.scale_spin.setRange(5, 95)
        self.scale_spin.setValue(35)
        self.scale_spin.setSuffix(" %")

        self.layer_combo = QComboBox()
        self.layer_combo.addItem("Encima del contenido", True)
        self.layer_combo.addItem("Detrás del contenido", False)

        self.color_btn = QPushButton(self._color_hex)
        self.color_btn.setObjectName("SecondaryButton")
        self.color_btn.clicked.connect(self._pick_color)

        self.range_edit = QLineEdit()
        self.range_edit.setPlaceholderText("Vacío = todas (ej. 1-3, 5)")

        adv_form.addRow("Opacidad (%):", self.opacity_slider)
        adv_form.addRow("Ángulo de rotación:", self.angle_spin)
        adv_form.addRow("Tamaño de fuente:", self.font_size_spin)
        adv_form.addRow("Escala de imagen:", self.scale_spin)
        adv_form.addRow("Capa:", self.layer_combo)
        adv_form.addRow("Color del texto:", self.color_btn)
        adv_form.addRow("Rango de páginas:", self.range_edit)
        self.advanced_panel.content_layout.addLayout(adv_form)

        self._toggle_mode()

    def _toggle_mode(self) -> None:
        is_text = self.rb_text.isChecked()
        self.text_edit.setEnabled(is_text)
        self.img_path_edit.setEnabled(not is_text)
        self.img_browse_btn.setEnabled(not is_text)

    def _pick_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar imagen para marca de agua",
            self.config.last_input_dir or str(Path.home()),
            "Imágenes (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if path:
            self.img_path_edit.setText(path)

    def _pick_color(self) -> None:
        color = QColorDialog.getColor()
        if color.isValid():
            self._color_hex = color.name().upper()
            self.color_btn.setText(self._color_hex)

    def build_task(self) -> tuple[Callable, str]:
        paths = self.drop_zone.get_paths()
        if not paths:
            raise ProcessingError("Selecciona un archivo PDF para aplicar la marca de agua.")
        src = paths[0]
        out_path = build_output_path(src, "_marca_agua", output_dir=self.resolve_output_dir(src), extension=".pdf")
        mode = "text" if self.rb_text.isChecked() else "image"
        text = self.text_edit.text().strip()
        img_raw = self.img_path_edit.text().strip()
        img_path = Path(img_raw) if img_raw else None
        position = str(self.pos_combo.currentData())

        use_adv = self.is_advanced()
        opacity = (self.opacity_slider.value() / 100.0) if use_adv else 0.30
        angle = self.angle_spin.value() if use_adv else None
        font_size = self.font_size_spin.value() if use_adv else 48
        img_scale = (self.scale_spin.value() / 100.0) if use_adv else 0.35
        overlay = bool(self.layer_combo.currentData()) if use_adv else True
        page_range = self.range_edit.text().strip() if use_adv else ""
        color_hex = self._color_hex

        def _run(progress_cb, cancel_check, temp_dir):
            return add_watermark(
                src,
                out_path,
                mode=mode,
                text=text,
                image_path=img_path,
                position=position,
                opacity=opacity,
                angle=angle,
                font_size=font_size,
                image_scale=img_scale,
                color_hex=color_hex,
                overlay=overlay,
                page_range=page_range,
                temp_dir=temp_dir,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )

        return _run, "watermark"


class PageNumbersView(BaseToolView):
    """Numeración de páginas configurable en encabezado o pie."""

    def __init__(self, spec: ToolSpec, config: AppConfig, task_manager: TaskManager, parent=None) -> None:
        self._color_hex = "#374151"
        super().__init__(
            spec,
            config,
            task_manager,
            multiple_files=False,
            action_label="Añadir numeración",
            allow_reorder=False,
            parent=parent,
        )

    def build_options(self) -> None:
        form = QFormLayout()
        self.format_combo = QComboBox()
        for key, label in NUMBER_FORMATS:
            self.format_combo.addItem(label, key)

        self.vpos_combo = QComboBox()
        self.vpos_combo.addItem("Pie de página", "bottom")
        self.vpos_combo.addItem("Encabezado", "top")

        self.hpos_combo = QComboBox()
        self.hpos_combo.addItem("Centro", "center")
        self.hpos_combo.addItem("Derecha", "right")
        self.hpos_combo.addItem("Izquierda", "left")

        form.addRow("Formato:", self.format_combo)
        form.addRow("Ubicación:", self.vpos_combo)
        form.addRow("Alineación:", self.hpos_combo)
        self.normal_options_layout.addLayout(form)

        assert self.advanced_panel is not None
        adv_form = QFormLayout()
        self.start_spin = QSpinBox()
        self.start_spin.setRange(0, 9999)
        self.start_spin.setValue(1)

        self.skip_first_cb = QCheckBox("Omitir portada (no numerar la página 1)")

        self.margin_x_spin = QDoubleSpinBox()
        self.margin_x_spin.setRange(4.0, 150.0)
        self.margin_x_spin.setValue(36.0)
        self.margin_x_spin.setSuffix(" pt")

        self.margin_y_spin = QDoubleSpinBox()
        self.margin_y_spin.setRange(4.0, 150.0)
        self.margin_y_spin.setValue(24.0)
        self.margin_y_spin.setSuffix(" pt")

        self.font_combo = QComboBox()
        for key, label in FONT_OPTIONS:
            self.font_combo.addItem(label, key)

        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(6, 48)
        self.font_size_spin.setValue(11)
        self.font_size_spin.setSuffix(" pt")

        self.color_btn = QPushButton(self._color_hex)
        self.color_btn.setObjectName("SecondaryButton")
        self.color_btn.clicked.connect(self._pick_color)

        self.range_edit = QLineEdit()
        self.range_edit.setPlaceholderText("Vacío = todas (ej. 2-10)")

        adv_form.addRow("Número inicial:", self.start_spin)
        adv_form.addRow("Margen horizontal:", self.margin_x_spin)
        adv_form.addRow("Margen vertical:", self.margin_y_spin)
        adv_form.addRow("Fuente:", self.font_combo)
        adv_form.addRow("Tamaño:", self.font_size_spin)
        adv_form.addRow("Color:", self.color_btn)
        adv_form.addRow("Rango de páginas:", self.range_edit)
        self.advanced_panel.content_layout.addWidget(self.skip_first_cb)
        self.advanced_panel.content_layout.addLayout(adv_form)

    def _pick_color(self) -> None:
        color = QColorDialog.getColor()
        if color.isValid():
            self._color_hex = color.name().upper()
            self.color_btn.setText(self._color_hex)

    def build_task(self) -> tuple[Callable, str]:
        paths = self.drop_zone.get_paths()
        if not paths:
            raise ProcessingError("Selecciona un archivo PDF para numerar sus páginas.")
        src = paths[0]
        out_path = build_output_path(src, "_numerado", output_dir=self.resolve_output_dir(src), extension=".pdf")
        fmt = str(self.format_combo.currentData())
        vpos = str(self.vpos_combo.currentData())
        hpos = str(self.hpos_combo.currentData())

        use_adv = self.is_advanced()
        start_num = self.start_spin.value() if use_adv else 1
        skip_first = self.skip_first_cb.isChecked() if use_adv else False
        mx = self.margin_x_spin.value() if use_adv else 36.0
        my = self.margin_y_spin.value() if use_adv else 24.0
        font_name = str(self.font_combo.currentData()) if use_adv else "helv"
        font_size = self.font_size_spin.value() if use_adv else 11
        page_range = self.range_edit.text().strip() if use_adv else ""
        color_hex = self._color_hex

        def _run(progress_cb, cancel_check, temp_dir):
            return add_page_numbers(
                src,
                out_path,
                format_style=fmt,
                vertical_pos=vpos,
                horizontal_pos=hpos,
                start_number=start_num,
                skip_first_page=skip_first,
                margin_x=mx,
                margin_y=my,
                font_name=font_name,
                font_size=font_size,
                color_hex=color_hex,
                page_range=page_range,
                temp_dir=temp_dir,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )

        return _run, "numbers"
