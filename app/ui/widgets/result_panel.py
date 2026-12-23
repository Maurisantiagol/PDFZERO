"""Pantalla de resultado con comparativa de tamaño Antes/Después y botón 'Abrir carpeta'."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.types import ToolResult
from app.ui.icons import render_svg_icon, render_svg_pixmap
from app.ui.theme import get_palette
from app.utils.files import format_bytes, open_in_file_manager


class ResultPanel(QWidget):
    """Muestra el éxito de una operación, ahorro de tamaño y accesos directos."""

    reset_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._last_result: ToolResult | None = None
        self._theme = "light"

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # Banner de éxito
        self.banner = QFrame()
        self.banner.setObjectName("SuccessBanner")
        banner_layout = QHBoxLayout(self.banner)
        banner_layout.setContentsMargins(16, 14, 16, 14)
        banner_layout.setSpacing(12)

        self.ok_icon = QLabel()
        self.ok_icon.setFixedSize(28, 28)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.title_label = QLabel("¡Listo! Archivo procesado correctamente")
        self.title_label.setStyleSheet("font-size: 15px; font-weight: 700;")
        self.summary_label = QLabel("")
        self.summary_label.setWordWrap(True)
        text_col.addWidget(self.title_label)
        text_col.addWidget(self.summary_label)

        banner_layout.addWidget(self.ok_icon)
        banner_layout.addLayout(text_col, 1)
        root.addWidget(self.banner)

        # Tarjetas comparativas de tamaño
        stats_row = QHBoxLayout()
        stats_row.setSpacing(10)

        self.before_value = QLabel("—")
        self.after_value = QLabel("—")
        self.diff_value = QLabel("—")

        stats_row.addWidget(self._make_stat_box("TAMAÑO ORIGINAL", self.before_value))
        stats_row.addWidget(self._make_stat_box("TAMAÑO RESULTADO", self.after_value))
        stats_row.addWidget(self._make_stat_box("DIFERENCIA / AHORRO", self.diff_value))
        root.addLayout(stats_row)

        # Lista de archivos generados
        files_title = QLabel("Archivos generados")
        files_title.setStyleSheet("font-weight: 700;")
        root.addWidget(files_title)

        self.files_list = QListWidget()
        self.files_list.setMaximumHeight(140)
        root.addWidget(self.files_list)

        # Botones de acción
        btns = QHBoxLayout()
        btns.setSpacing(10)

        self.open_folder_btn = QPushButton("Abrir carpeta")
        self.open_folder_btn.setObjectName("PrimaryButton")
        self.open_folder_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_folder_btn.clicked.connect(self._open_folder)

        self.another_btn = QPushButton("Procesar otro archivo")
        self.another_btn.setObjectName("SecondaryButton")
        self.another_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.another_btn.clicked.connect(self.reset_requested.emit)

        btns.addWidget(self.open_folder_btn)
        btns.addWidget(self.another_btn)
        btns.addStretch(1)
        root.addLayout(btns)

        self.apply_theme("light")

    def _make_stat_box(self, title: str, value_label: QLabel) -> QFrame:
        box = QFrame()
        box.setObjectName("StatBox")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)
        lbl = QLabel(title)
        lbl.setObjectName("MutedLabel")
        lbl.setStyleSheet("font-size: 11px; font-weight: 700;")
        value_label.setStyleSheet("font-size: 18px; font-weight: 800;")
        lay.addWidget(lbl)
        lay.addWidget(value_label)
        return box

    def apply_theme(self, theme_name: str) -> None:
        self._theme = theme_name
        p = get_palette(theme_name)
        self.ok_icon.setPixmap(render_svg_pixmap("check_circle", color=p["success"], size=26))
        self.open_folder_btn.setIcon(render_svg_icon("folder", color="#FFFFFF", size=18))

    def show_result(self, result: ToolResult) -> None:
        self._last_result = result
        p = get_palette(self._theme)
        self.summary_label.setText(result.summary)
        self.before_value.setText(format_bytes(result.input_bytes))
        self.after_value.setText(format_bytes(result.output_bytes))

        pct = result.reduction_percent
        if result.bytes_saved > 0:
            self.diff_value.setText(f"-{pct:.1f}% ({format_bytes(result.bytes_saved)})")
            self.diff_value.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {p['success']};")
        elif result.bytes_saved < 0:
            diff_abs = abs(result.bytes_saved)
            self.diff_value.setText(f"+{abs(pct):.1f}% (+{format_bytes(diff_abs)})")
            self.diff_value.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {p['text_muted']};")
        else:
            self.diff_value.setText("Sin cambios")
            self.diff_value.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {p['text_muted']};")

        self.files_list.clear()
        for out_path in result.output_paths:
            size_txt = format_bytes(out_path.stat().st_size) if out_path.exists() else ""
            self.files_list.addItem(f"{out_path.name}  ({size_txt})  —  {out_path.parent}")

    def _open_folder(self) -> None:
        if self._last_result is None:
            return
        if len(self._last_result.output_paths) == 1:
            open_in_file_manager(self._last_result.output_paths[0])
        else:
            open_in_file_manager(self._last_result.output_dir)
