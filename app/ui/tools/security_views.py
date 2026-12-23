"""Vistas de la categoría Seguridad: Proteger PDF, Desbloquear PDF y Limpiar metadatos."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
)

from app.core.exceptions import LocalPDFError, ProcessingError
from app.core.security import clean_metadata, inspect_metadata, protect_pdf, unlock_pdf
from app.ui.catalog import ToolSpec
from app.ui.tools.base_tool_view import BaseToolView
from app.utils.config import AppConfig
from app.utils.files import build_output_path
from app.workers.task_runner import TaskManager


class ProtectPDFView(BaseToolView):
    """Proteger PDF con cifrado AES-256 y permisos granulares."""

    def __init__(self, spec: ToolSpec, config: AppConfig, task_manager: TaskManager, parent=None) -> None:
        super().__init__(
            spec,
            config,
            task_manager,
            multiple_files=False,
            action_label="Proteger PDF con AES-256",
            allow_reorder=False,
            parent=parent,
        )

    def build_options(self) -> None:
        form = QFormLayout()
        self.user_pw_edit = QLineEdit()
        self.user_pw_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.user_pw_edit.setPlaceholderText("Contraseña para abrir el PDF")

        self.confirm_pw_edit = QLineEdit()
        self.confirm_pw_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_pw_edit.setPlaceholderText("Repite la contraseña")

        form.addRow("Contraseña de apertura:", self.user_pw_edit)
        form.addRow("Confirmar contraseña:", self.confirm_pw_edit)
        self.normal_options_layout.addLayout(form)

        assert self.advanced_panel is not None
        adv_form = QFormLayout()
        self.owner_pw_edit = QLineEdit()
        self.owner_pw_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.owner_pw_edit.setPlaceholderText("Opcional: distinta a la de apertura para cambiar permisos")
        adv_form.addRow("Contraseña de propietario:", self.owner_pw_edit)

        self.allow_print_cb = QCheckBox("Permitir imprimir el documento")
        self.allow_print_cb.setChecked(True)
        self.allow_copy_cb = QCheckBox("Permitir copiar texto y gráficos")
        self.allow_copy_cb.setChecked(True)
        self.allow_modify_cb = QCheckBox("Permitir editar y añadir anotaciones")
        self.allow_modify_cb.setChecked(False)

        self.advanced_panel.content_layout.addLayout(adv_form)
        self.advanced_panel.content_layout.addWidget(self.allow_print_cb)
        self.advanced_panel.content_layout.addWidget(self.allow_copy_cb)
        self.advanced_panel.content_layout.addWidget(self.allow_modify_cb)

    def build_task(self) -> tuple[Callable, str]:
        paths = self.drop_zone.get_paths()
        if not paths:
            raise ProcessingError("Selecciona un archivo PDF para proteger.")
        user_pw = self.user_pw_edit.text()
        confirm = self.confirm_pw_edit.text()
        if not user_pw:
            raise ProcessingError("Escribe una contraseña de apertura.")
        if user_pw != confirm:
            raise ProcessingError("Las contraseñas no coinciden. Verifícalas.")

        use_adv = self.is_advanced()
        owner_pw = self.owner_pw_edit.text() if use_adv else ""
        allow_print = self.allow_print_cb.isChecked() if use_adv else True
        allow_copy = self.allow_copy_cb.isChecked() if use_adv else True
        allow_modify = self.allow_modify_cb.isChecked() if use_adv else False

        src = paths[0]
        out_path = build_output_path(src, "_protegido", output_dir=self.resolve_output_dir(src), extension=".pdf")

        def _run(progress_cb, cancel_check, temp_dir):
            return protect_pdf(
                src,
                out_path,
                user_password=user_pw,
                owner_password=owner_pw,
                allow_print=allow_print,
                allow_copy=allow_copy,
                allow_modify=allow_modify,
                temp_dir=temp_dir,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )

        return _run, "protect"


class UnlockPDFView(BaseToolView):
    """Desbloquear PDF ingresando la contraseña válida."""

    def __init__(self, spec: ToolSpec, config: AppConfig, task_manager: TaskManager, parent=None) -> None:
        super().__init__(
            spec,
            config,
            task_manager,
            multiple_files=False,
            action_label="Desbloquear PDF",
            has_advanced=False,
            allow_reorder=False,
            parent=parent,
        )

    def build_options(self) -> None:
        form = QFormLayout()
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("Ingresa la contraseña actual del documento")
        form.addRow("Contraseña actual:", self.password_edit)
        self.normal_options_layout.addLayout(form)

        note = QLabel("Solo es posible desbloquear documentos si conoces una contraseña válida.")
        note.setObjectName("MutedLabel")
        self.normal_options_layout.addWidget(note)

    def build_task(self) -> tuple[Callable, str]:
        paths = self.drop_zone.get_paths()
        if not paths:
            raise ProcessingError("Selecciona un archivo PDF para desbloquear.")
        src = paths[0]
        password = self.password_edit.text()
        out_path = build_output_path(src, "_desbloqueado", output_dir=self.resolve_output_dir(src), extension=".pdf")

        def _run(progress_cb, cancel_check, temp_dir):
            return unlock_pdf(
                src,
                out_path,
                password=password,
                temp_dir=temp_dir,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )

        return _run, "unlock"


class CleanMetadataView(BaseToolView):
    """Limpiar metadatos: muestra metadatos actuales y los borra por completo."""

    def __init__(self, spec: ToolSpec, config: AppConfig, task_manager: TaskManager, parent=None) -> None:
        super().__init__(
            spec,
            config,
            task_manager,
            multiple_files=False,
            action_label="Borrar todos los metadatos",
            has_advanced=False,
            allow_reorder=False,
            parent=parent,
        )

    def build_options(self) -> None:
        self.meta_status = QLabel("Carga un archivo PDF para inspeccionar sus metadatos actuales.")
        self.meta_status.setObjectName("MutedLabel")
        self.normal_options_layout.addWidget(self.meta_status)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Campo", "Valor actual"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setMaximumHeight(240)
        self.normal_options_layout.addWidget(self.table)

    def on_files_changed(self, paths: list[Path]) -> None:
        self.table.setRowCount(0)
        if not paths:
            self.meta_status.setText("Carga un archivo PDF para inspeccionar sus metadatos actuales.")
            return
        try:
            meta = inspect_metadata(paths[0])
        except LocalPDFError as exc:
            self.meta_status.setText(str(exc))
            return

        rows = [
            ("Título", meta.title),
            ("Autor", meta.author),
            ("Asunto", meta.subject),
            ("Palabras clave", meta.keywords),
            ("Creador", meta.creator),
            ("Productor", meta.producer),
            ("Fecha de creación", meta.creation_date),
            ("Fecha de modificación", meta.mod_date),
            ("Metadatos XML/XMP", f"Presentes ({meta.xmp_length} bytes)" if meta.has_xmp else "Ninguno"),
        ]
        self.table.setRowCount(len(rows))
        for r_idx, (field, val) in enumerate(rows):
            self.table.setItem(r_idx, 0, QTableWidgetItem(field))
            self.table.setItem(r_idx, 1, QTableWidgetItem(val if val else "—"))

        if meta.is_empty:
            self.meta_status.setText("Este documento no contiene metadatos identificables.")
        else:
            self.meta_status.setText("Se detectaron metadatos. Pulsa el botón inferior para eliminarlos por completo.")

    def build_task(self) -> tuple[Callable, str]:
        paths = self.drop_zone.get_paths()
        if not paths:
            raise ProcessingError("Selecciona un archivo PDF para limpiar sus metadatos.")
        src = paths[0]
        out_path = build_output_path(src, "_sin_metadatos", output_dir=self.resolve_output_dir(src), extension=".pdf")

        def _run(progress_cb, cancel_check, temp_dir):
            return clean_metadata(
                src,
                out_path,
                temp_dir=temp_dir,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )

        return _run, "metadata"
