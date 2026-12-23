"""Vistas de la categoría Optimizar: Comprimir PDF y Reparar PDF."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QVBoxLayout,
)

from app.core.exceptions import ProcessingError
from app.core.optimize import compress_pdf, compress_pdfs_batch, repair_pdf
from app.ui.catalog import ToolSpec
from app.ui.tools.base_tool_view import BaseToolView
from app.utils.config import AppConfig
from app.utils.files import build_output_path
from app.utils.presets import COMPRESSION_PRESETS
from app.workers.task_runner import TaskManager


class _PresetCard(QFrame):
    """Tarjeta seleccionable para los 3 niveles de compresión."""

    def __init__(self, key: str, label: str, description: str, on_click: Callable[[str], None]) -> None:
        super().__init__()
        self.key = key
        self._on_click = on_click
        self.setObjectName("PresetCard")
        self.setProperty("selected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(4)
        title = QLabel(label)
        title.setStyleSheet("font-size: 15px; font-weight: 700;")
        desc = QLabel(description)
        desc.setObjectName("MutedLabel")
        desc.setWordWrap(True)
        lay.addWidget(title)
        lay.addWidget(desc, 1)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_click(self.key)
        super().mouseReleaseEvent(event)

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", selected)
        self.style().unpolish(self)
        self.style().polish(self)


class CompressPDFView(BaseToolView):
    """Comprimir PDF: 3 presets claros en Normal y ajustes precisos/lote en Avanzado."""

    def __init__(self, spec: ToolSpec, config: AppConfig, task_manager: TaskManager, parent=None) -> None:
        self._selected_level = "recommended"
        super().__init__(
            spec,
            config,
            task_manager,
            multiple_files=True,
            action_label="Comprimir PDF ahora",
            allow_reorder=False,
            parent=parent,
        )

    def build_options(self) -> None:
        row = QHBoxLayout()
        row.setSpacing(10)
        self._cards: dict[str, _PresetCard] = {}
        for key in ("low", "recommended", "extreme"):
            preset = COMPRESSION_PRESETS[key]
            card = _PresetCard(key, preset.label, preset.description, self._select_level)
            self._cards[key] = card
            row.addWidget(card, 1)
        self.normal_options_layout.addLayout(row)

        assert self.advanced_panel is not None
        form = QFormLayout()
        form.setSpacing(8)

        self.dpi_spin = QSpinBox()
        self.dpi_spin.setRange(36, 600)
        self.dpi_spin.setSuffix(" DPI")

        self.quality_spin = QSpinBox()
        self.quality_spin.setRange(20, 95)
        self.quality_spin.setSuffix(" %")

        self.grayscale_cb = QCheckBox("Convertir imágenes a escala de grises (ahorro extra)")
        self.structural_cb = QCheckBox("Optimización estructural profunda (garbage=4, deflate=True)")
        self.structural_cb.setChecked(True)

        form.addRow("DPI máximo de imágenes:", self.dpi_spin)
        form.addRow("Calidad JPEG:", self.quality_spin)
        self.advanced_panel.content_layout.addLayout(form)
        self.advanced_panel.content_layout.addWidget(self.grayscale_cb)
        self.advanced_panel.content_layout.addWidget(self.structural_cb)

        self._select_level("recommended")

    def _select_level(self, level: str) -> None:
        self._selected_level = level
        for k, card in self._cards.items():
            card.set_selected(k == level)
        preset = COMPRESSION_PRESETS[level]
        self.dpi_spin.setValue(preset.max_dpi)
        self.quality_spin.setValue(preset.jpeg_quality)

    def build_task(self) -> tuple[Callable, str]:
        paths = self.drop_zone.get_paths()
        if not paths:
            raise ProcessingError("Selecciona al menos un archivo PDF para comprimir.")

        use_adv = self.is_advanced()
        level = self._selected_level
        max_dpi = self.dpi_spin.value() if use_adv else None
        quality = self.quality_spin.value() if use_adv else None
        grayscale = self.grayscale_cb.isChecked() if use_adv else False
        garbage = 4 if (not use_adv or self.structural_cb.isChecked()) else 1
        deflate = True if (not use_adv or self.structural_cb.isChecked()) else False
        out_dir = self.resolve_output_dir(paths[0])

        if len(paths) > 1:
            def _run_batch(progress_cb, cancel_check, temp_dir):
                return compress_pdfs_batch(
                    paths,
                    out_dir,
                    level=level,
                    max_dpi=max_dpi,
                    jpeg_quality=quality,
                    grayscale=grayscale,
                    garbage=garbage,
                    deflate=deflate,
                    temp_dir=temp_dir,
                    progress_cb=progress_cb,
                    cancel_check=cancel_check,
                )

            return _run_batch, "compress_batch"

        src = paths[0]
        out_path = build_output_path(src, "_comprimido", output_dir=out_dir, extension=".pdf")

        def _run_single(progress_cb, cancel_check, temp_dir):
            return compress_pdf(
                src,
                out_path,
                level=level,
                max_dpi=max_dpi,
                jpeg_quality=quality,
                grayscale=grayscale,
                garbage=garbage,
                deflate=deflate,
                temp_dir=temp_dir,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )

        return _run_single, "compress"


class RepairPDFView(BaseToolView):
    """Reparar PDF: reescritura limpia de estructura interna."""

    def __init__(self, spec: ToolSpec, config: AppConfig, task_manager: TaskManager, parent=None) -> None:
        super().__init__(
            spec,
            config,
            task_manager,
            multiple_files=False,
            action_label="Reparar PDF ahora",
            has_advanced=False,
            allow_reorder=False,
            parent=parent,
        )

    def build_options(self) -> None:
        note = QLabel(
            "LocalPDF reconstruirá las tablas internas, limpiará bytes sobrantes al inicio del archivo "
            "y rescatará todas las páginas legibles en un nuevo PDF sano (sin tocar el original)."
        )
        note.setWordWrap(True)
        note.setObjectName("MutedLabel")
        self.normal_options_layout.addWidget(note)

    def build_task(self) -> tuple[Callable, str]:
        paths = self.drop_zone.get_paths()
        if not paths:
            raise ProcessingError("Selecciona un archivo PDF para reparar.")
        src = paths[0]
        out_path = build_output_path(src, "_reparado", output_dir=self.resolve_output_dir(src), extension=".pdf")

        def _run(progress_cb, cancel_check, temp_dir):
            return repair_pdf(
                src,
                out_path,
                temp_dir=temp_dir,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )

        return _run, "repair"
