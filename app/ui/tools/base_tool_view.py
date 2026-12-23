"""Plantilla común de flujo en 3 pasos para todas las herramientas de LocalPDF."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core.types import ToolResult
from app.ui.catalog import ToolSpec
from app.ui.icons import render_svg_icon, render_svg_pixmap
from app.ui.theme import get_palette
from app.ui.widgets.collapsible_panel import CollapsibleAdvancedPanel
from app.ui.widgets.drop_zone import DropZoneWidget
from app.ui.widgets.progress_panel import ProgressPanel
from app.ui.widgets.result_panel import ResultPanel
from app.utils.config import AppConfig
from app.workers.task_runner import CancelToken, TaskManager


class BaseToolView(QWidget):
    """Estructura visual estándar: Paso 1 (Archivos) -> Paso 2 (Opciones) -> Paso 3 (Ejecutar/Resultado)."""

    def __init__(
        self,
        spec: ToolSpec,
        config: AppConfig,
        task_manager: TaskManager,
        *,
        multiple_files: bool = False,
        allowed_extensions: set[str] | None = None,
        file_filter: str = "Archivos PDF (*.pdf)",
        action_label: str = "Procesar PDF",
        has_advanced: bool = True,
        allow_reorder: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.spec = spec
        self.config = config
        self.task_manager = task_manager
        self._active_token: CancelToken | None = None
        self._theme = config.theme

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(self.scroll)

        container = QWidget()
        self.scroll.setWidget(container)
        self.main_layout = QVBoxLayout(container)
        self.main_layout.setContentsMargins(28, 22, 28, 28)
        self.main_layout.setSpacing(16)

        # Cabecera de la herramienta
        header = QHBoxLayout()
        header.setSpacing(14)

        self.header_icon = QLabel()
        self.header_icon.setFixedSize(48, 48)
        self.header_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.header_icon.setStyleSheet(
            f"background-color: {spec.accent_color}1F; border-radius: 12px;"
        )
        self.header_icon.setPixmap(render_svg_pixmap(spec.icon_name, color=spec.accent_color, size=26))

        h_text = QVBoxLayout()
        h_text.setSpacing(2)
        title = QLabel(spec.name)
        title.setObjectName("ToolTitle")
        desc = QLabel(spec.short_desc)
        desc.setObjectName("ToolDesc")
        h_text.addWidget(title)
        h_text.addWidget(desc)

        header.addWidget(self.header_icon)
        header.addLayout(h_text, 1)
        self.main_layout.addLayout(header)

        # Paso 1: Selección de archivos
        self.step1_card, self.step1_layout = self._make_step_card("1", "Selecciona tus archivos")
        self.drop_zone = DropZoneWidget(
            multiple=multiple_files,
            allowed_extensions=allowed_extensions,
            file_filter=file_filter,
            allow_reorder=allow_reorder,
        )
        self.drop_zone.set_last_dir(config.last_input_dir)
        self.drop_zone.files_changed.connect(self._on_files_changed_internal)
        self.step1_layout.addWidget(self.drop_zone)
        self.main_layout.addWidget(self.step1_card)

        # Paso 2: Opciones (Normal + Avanzado desplegable)
        self.step2_card, self.step2_layout = self._make_step_card("2", "Ajusta las opciones (opcional)")
        self.normal_options_layout = QVBoxLayout()
        self.normal_options_layout.setSpacing(10)
        self.step2_layout.addLayout(self.normal_options_layout)

        self.advanced_panel: CollapsibleAdvancedPanel | None = None
        if has_advanced:
            self.advanced_panel = CollapsibleAdvancedPanel()
            self.advanced_panel.toggled.connect(self.on_advanced_toggled)
            self.step2_layout.addWidget(self.advanced_panel)
        self.main_layout.addWidget(self.step2_card)

        # Paso 3: Carpeta destino, ejecución y resultado
        self.step3_card, self.step3_layout = self._make_step_card("3", "Guardar y procesar")

        out_row = QHBoxLayout()
        out_row.setSpacing(8)
        out_label = QLabel("Carpeta de salida:")
        out_label.setStyleSheet("font-weight: 600;")
        self.output_dir_edit = QLineEdit(config.last_output_dir)
        self.output_dir_edit.setPlaceholderText("Misma carpeta que el archivo original (sin sobrescribir)")
        self.output_browse_btn = QPushButton("Elegir...")
        self.output_browse_btn.setObjectName("SecondaryButton")
        self.output_browse_btn.clicked.connect(self._choose_output_dir)
        out_row.addWidget(out_label)
        out_row.addWidget(self.output_dir_edit, 1)
        out_row.addWidget(self.output_browse_btn)
        self.step3_layout.addLayout(out_row)

        self.extra_step3_layout = QHBoxLayout()
        self.step3_layout.addLayout(self.extra_step3_layout)

        self.progress_panel = ProgressPanel(action_label=action_label)
        self.progress_panel.action_clicked.connect(self.run_action)
        self.progress_panel.cancel_clicked.connect(self.cancel_action)
        self.step3_layout.addWidget(self.progress_panel)

        self.result_panel = ResultPanel()
        self.result_panel.setVisible(False)
        self.result_panel.reset_requested.connect(self.reset_view)
        self.step3_layout.addWidget(self.result_panel)

        self.main_layout.addWidget(self.step3_card)
        self.main_layout.addStretch(1)

        self.build_options()
        if self.advanced_panel is not None and config.advanced_mode_default:
            self.advanced_panel.set_advanced(True)
        self.apply_theme(config.theme)

    def _make_step_card(self, number: str, title: str) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("StepCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(10)
        badge = QLabel(number)
        badge.setObjectName("StepBadge")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl = QLabel(title)
        lbl.setObjectName("StepTitle")
        top.addWidget(badge)
        top.addWidget(lbl, 1)
        layout.addLayout(top)
        return card, layout

    def build_options(self) -> None:
        """Sobrescrito por cada subclase para poblar Paso 2."""

    def on_files_changed(self, paths: list[Path]) -> None:
        """Hook opcional cuando cambia la selección de archivos."""

    def on_advanced_toggled(self, enabled: bool) -> None:
        """Hook opcional al alternar entre Modo Normal y Modo Avanzado."""

    def build_task(self) -> tuple[Callable, str]:
        """Devuelve (callable, prefijo_temporal) que ejecuta la operación en segundo plano."""
        raise NotImplementedError

    def _on_files_changed_internal(self, paths: list[Path]) -> None:
        if paths:
            self.config.last_input_dir = str(paths[0].parent)
            try:
                self.config.save()
            except OSError:
                pass
        self.result_panel.setVisible(False)
        self.progress_panel.clear_status()
        self.on_files_changed(paths)

    def _choose_output_dir(self) -> None:
        start = self.output_dir_edit.text().strip() or self.config.last_input_dir or str(Path.home())
        chosen = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta de salida", start)
        if chosen:
            self.output_dir_edit.setText(chosen)
            self.config.last_output_dir = chosen
            try:
                self.config.save()
            except OSError:
                pass

    def resolve_output_dir(self, reference_path: Path) -> Path:
        raw = self.output_dir_edit.text().strip()
        if raw:
            return Path(raw)
        return reference_path.parent

    def is_advanced(self) -> bool:
        return bool(self.advanced_panel is not None and self.advanced_panel.is_advanced())

    def set_advanced_mode(self, enabled: bool) -> None:
        if self.advanced_panel is not None:
            self.advanced_panel.set_advanced(enabled)

    def run_action(self) -> None:
        self.result_panel.setVisible(False)
        try:
            task_fn, prefix = self.build_task()
        except Exception as exc:
            self.progress_panel.show_error(str(exc))
            return

        self.progress_panel.set_busy(True, "Preparando operación...")
        self._active_token = self.task_manager.submit(
            task_fn,
            task_prefix=prefix,
            on_progress=self.progress_panel.update_progress,
            on_finished=self._handle_finished,
            on_error=self._handle_error,
            on_cancelled=self._handle_cancelled,
        )

    def cancel_action(self) -> None:
        if self._active_token is not None:
            self._active_token.cancel()
            self.progress_panel.status_label.setText("Cancelando operación...")

    def _handle_finished(self, result: object) -> None:
        self._active_token = None
        self.progress_panel.set_busy(False)
        self.progress_panel.clear_status()
        if isinstance(result, ToolResult):
            self.result_panel.show_result(result)
            self.result_panel.setVisible(True)
            self.config.add_recent_tool(self.spec.id)

    def _handle_error(self, message: str) -> None:
        self._active_token = None
        self.progress_panel.show_error(message)

    def _handle_cancelled(self) -> None:
        self._active_token = None
        self.progress_panel.set_busy(False)
        self.progress_panel.show_error("La operación fue cancelada. No se modificó ningún archivo original.")

    def reset_view(self) -> None:
        self.drop_zone.clear()
        self.result_panel.setVisible(False)
        self.progress_panel.clear_status()

    def apply_theme(self, theme_name: str) -> None:
        self._theme = theme_name
        p = get_palette(theme_name)
        self.drop_zone.apply_theme(theme_name)
        self.progress_panel.apply_theme(theme_name)
        self.result_panel.apply_theme(theme_name)
        self.output_browse_btn.setIcon(render_svg_icon("folder", color=p["text"], size=16))
        if self.advanced_panel is not None:
            self.advanced_panel.set_theme_colors(p["primary"], p["border_strong"])
