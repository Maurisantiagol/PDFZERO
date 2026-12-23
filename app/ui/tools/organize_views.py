"""Vistas de la categoría Organizar: Unir PDF, Dividir PDF y Organizar páginas."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QSpinBox,
)

from app.core.exceptions import ProcessingError
from app.core.organize import merge_pdfs, organize_pdf, split_pdf
from app.core.renderer import render_all_thumbnails
from app.core.types import MergeInput
from app.ui.catalog import ToolSpec
from app.ui.tools.base_tool_view import BaseToolView
from app.ui.widgets.thumbnail_grid import ThumbnailGridWidget
from app.utils.config import AppConfig
from app.utils.files import build_output_path
from app.workers.task_runner import TaskManager


class MergePDFView(BaseToolView):
    """Unir PDF: reordenar arrastrando, marcadores automáticos y rangos por archivo."""

    def __init__(self, spec: ToolSpec, config: AppConfig, task_manager: TaskManager, parent=None) -> None:
        super().__init__(
            spec,
            config,
            task_manager,
            multiple_files=True,
            action_label="Unir PDFs ahora",
            allow_reorder=True,
            parent=parent,
        )

    def build_options(self) -> None:
        info = QLabel("Arrastra los archivos en la lista de arriba para elegir el orden final del documento.")
        info.setObjectName("MutedLabel")
        self.normal_options_layout.addWidget(info)

        out_row = QFormLayout()
        self.output_name_edit = QLineEdit()
        self.output_name_edit.setPlaceholderText("Opcional: nombre del archivo unido (ej. informe_final)")
        out_row.addRow("Nombre de salida:", self.output_name_edit)
        self.normal_options_layout.addLayout(out_row)

        assert self.advanced_panel is not None
        self.bookmarks_cb = QCheckBox("Generar marcadores automáticos por cada archivo PDF")
        self.bookmarks_cb.setChecked(True)
        adv_hint = QLabel("También se habilitaron campos de rango en cada fila (ej. «1-3, 5») para elegir páginas por archivo.")
        adv_hint.setObjectName("MutedLabel")
        adv_hint.setWordWrap(True)
        self.advanced_panel.content_layout.addWidget(self.bookmarks_cb)
        self.advanced_panel.content_layout.addWidget(adv_hint)

    def on_advanced_toggled(self, enabled: bool) -> None:
        self.drop_zone.set_range_inputs_visible(enabled)

    def build_task(self) -> tuple[Callable, str]:
        entries = self.drop_zone.get_entries()
        if len(entries) < 2:
            raise ProcessingError("Agrega al menos 2 archivos PDF para poder unirlos.")

        use_adv = self.is_advanced()
        merge_inputs = [
            MergeInput(
                path=e.path,
                page_range=e.page_range if use_adv else None,
                bookmark_title=e.path.stem,
            )
            for e in entries
        ]
        out_dir = self.resolve_output_dir(entries[0].path)
        custom_stem = self.output_name_edit.text().strip()
        if custom_stem:
            if not custom_stem.lower().endswith(".pdf"):
                custom_stem += ".pdf"
            out_path = out_dir / custom_stem
        else:
            out_path = build_output_path(entries[0].path, "_unido", output_dir=out_dir, extension=".pdf")

        add_bookmarks = use_adv and self.bookmarks_cb.isChecked()

        def _run(progress_cb, cancel_check, temp_dir):
            return merge_pdfs(
                merge_inputs,
                out_path,
                add_bookmarks=add_bookmarks,
                temp_dir=temp_dir,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )

        return _run, "merge"


class SplitPDFView(BaseToolView):
    """Dividir PDF: rango simple, páginas individuales, cada N páginas y múltiples rangos."""

    def __init__(self, spec: ToolSpec, config: AppConfig, task_manager: TaskManager, parent=None) -> None:
        super().__init__(
            spec,
            config,
            task_manager,
            multiple_files=False,
            action_label="Dividir PDF ahora",
            allow_reorder=False,
            parent=parent,
        )

    def build_options(self) -> None:
        self.mode_group = QButtonGroup(self)
        self.rb_range = QRadioButton("Extraer un rango específico (ej. 1-3, 5, 8-10)")
        self.rb_individual = QRadioButton("Separar en archivos individuales (1 página por PDF)")
        self.rb_every_n = QRadioButton("Dividir cada N páginas")
        self.rb_multi = QRadioButton("Múltiples rangos simultáneos (separados por ;)")

        self.rb_range.setChecked(True)
        for rb in (self.rb_range, self.rb_individual, self.rb_every_n, self.rb_multi):
            self.mode_group.addButton(rb)

        self.normal_options_layout.addWidget(self.rb_range)
        self.range_edit = QLineEdit()
        self.range_edit.setPlaceholderText("Ejemplo: 1-3, 5, 8-10")
        self.normal_options_layout.addWidget(self.range_edit)
        self.normal_options_layout.addWidget(self.rb_individual)

        assert self.advanced_panel is not None
        adv_form = QFormLayout()
        adv_form.setSpacing(8)
        self.every_n_spin = QSpinBox()
        self.every_n_spin.setRange(1, 500)
        self.every_n_spin.setValue(2)
        self.multi_range_edit = QLineEdit()
        self.multi_range_edit.setPlaceholderText("Ejemplo: 1-2; 3-5; 6")
        self.prefix_edit = QLineEdit()
        self.prefix_edit.setPlaceholderText("Opcional (por defecto el nombre original)")

        adv_form.addRow(self.rb_every_n, self.every_n_spin)
        adv_form.addRow(self.rb_multi, self.multi_range_edit)
        adv_form.addRow("Prefijo de salida:", self.prefix_edit)
        self.advanced_panel.content_layout.addLayout(adv_form)

    def build_task(self) -> tuple[Callable, str]:
        paths = self.drop_zone.get_paths()
        if not paths:
            raise ProcessingError("Selecciona un archivo PDF para dividir.")
        src = paths[0]
        out_dir = self.resolve_output_dir(src)

        if self.is_advanced() and self.rb_every_n.isChecked():
            mode = "every_n"
        elif self.is_advanced() and self.rb_multi.isChecked():
            mode = "multi_ranges"
        elif self.rb_individual.isChecked():
            mode = "individual"
        else:
            mode = "range"

        page_range = self.range_edit.text().strip()
        every_n = self.every_n_spin.value()
        multi_ranges = self.multi_range_edit.text().strip()
        prefix = self.prefix_edit.text().strip() if self.is_advanced() else ""

        def _run(progress_cb, cancel_check, temp_dir):
            return split_pdf(
                src,
                out_dir,
                mode=mode,
                page_range=page_range,
                every_n=every_n,
                multi_ranges=multi_ranges,
                prefix=prefix,
                temp_dir=temp_dir,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )

        return _run, "split"


class OrganizePagesView(BaseToolView):
    """Organizar páginas: cuadrícula de miniaturas para rotar, eliminar, reordenar y extraer."""

    def __init__(self, spec: ToolSpec, config: AppConfig, task_manager: TaskManager, parent=None) -> None:
        self._extract_selected_only = False
        super().__init__(
            spec,
            config,
            task_manager,
            multiple_files=False,
            action_label="Guardar documento organizado",
            has_advanced=False,
            allow_reorder=False,
            parent=parent,
        )

    def build_options(self) -> None:
        self.thumb_grid = ThumbnailGridWidget()
        self.normal_options_layout.addWidget(self.thumb_grid)

        self.extract_btn = QPushButton("Extraer solo seleccionadas")
        self.extract_btn.setObjectName("SecondaryButton")
        self.extract_btn.setMinimumHeight(42)
        self.extract_btn.clicked.connect(self._run_extract_selected)
        self.extra_step3_layout.addWidget(self.extract_btn)
        self.extra_step3_layout.addStretch(1)

    def on_files_changed(self, paths: list[Path]) -> None:
        if not paths:
            self.thumb_grid.clear()
            return
        src = paths[0]
        self.thumb_grid.summary_label.setText(f"Cargando miniaturas de «{src.name}»...")

        def _load(progress_cb, cancel_check, temp_dir):
            return render_all_thumbnails(src, max_width=160, progress_cb=progress_cb, cancel_check=cancel_check)

        def _done(thumbs):
            self.thumb_grid.load_thumbnails(thumbs)

        def _err(msg: str):
            self.thumb_grid.clear()
            self.progress_panel.show_error(msg)

        self.task_manager.submit(
            _load,
            task_prefix="thumbs",
            on_finished=_done,
            on_error=_err,
        )

    def _run_extract_selected(self) -> None:
        self._extract_selected_only = True
        try:
            self.run_action()
        finally:
            self._extract_selected_only = False

    def build_task(self) -> tuple[Callable, str]:
        paths = self.drop_zone.get_paths()
        if not paths:
            raise ProcessingError("Selecciona un archivo PDF para organizar sus páginas.")
        src = paths[0]
        selected_only = self._extract_selected_only
        operations = self.thumb_grid.get_operations(selected_only=selected_only)
        if not operations:
            msg = (
                "Selecciona al menos una miniatura para extraer."
                if selected_only
                else "No quedan páginas activas para guardar."
            )
            raise ProcessingError(msg)

        suffix = "_extraido" if selected_only else "_organizado"
        out_path = build_output_path(src, suffix, output_dir=self.resolve_output_dir(src), extension=".pdf")

        def _run(progress_cb, cancel_check, temp_dir):
            return organize_pdf(
                src,
                out_path,
                operations,
                temp_dir=temp_dir,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )

        return _run, "organize"

    def apply_theme(self, theme_name: str) -> None:
        super().apply_theme(theme_name)
        if hasattr(self, "thumb_grid"):
            self.thumb_grid.apply_theme(theme_name)
