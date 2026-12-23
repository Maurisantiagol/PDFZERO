"""Panel de ejecución (Paso 3): botón principal, barra de progreso, cancelación y alertas."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.icons import render_svg_pixmap
from app.ui.theme import get_palette


class ProgressPanel(QWidget):
    """Gestiona la acción principal, progreso real en vivo, cancelación y errores."""

    action_clicked = Signal()
    cancel_clicked = Signal()

    def __init__(self, action_label: str = "Procesar", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = "light"
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.action_btn = QPushButton(action_label)
        self.action_btn.setObjectName("PrimaryButton")
        self.action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.action_btn.setMinimumHeight(42)
        self.action_btn.clicked.connect(self.action_clicked.emit)

        self.cancel_btn = QPushButton("Cancelar")
        self.cancel_btn.setObjectName("SecondaryButton")
        self.cancel_btn.setMinimumHeight(42)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self.cancel_clicked.emit)

        btn_row.addWidget(self.action_btn, 1)
        btn_row.addWidget(self.cancel_btn)
        root.addLayout(btn_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        root.addWidget(self.progress_bar)

        self.status_label = QLabel("")
        self.status_label.setObjectName("MutedLabel")
        self.status_label.setVisible(False)
        root.addWidget(self.status_label)

        self.error_banner = QFrame()
        self.error_banner.setObjectName("ErrorBanner")
        err_layout = QHBoxLayout(self.error_banner)
        err_layout.setContentsMargins(12, 10, 12, 10)
        err_layout.setSpacing(10)
        self.error_icon = QLabel()
        self.error_icon.setFixedSize(22, 22)
        self.error_text = QLabel("")
        self.error_text.setWordWrap(True)
        err_layout.addWidget(self.error_icon, 0, Qt.AlignmentFlag.AlignTop)
        err_layout.addWidget(self.error_text, 1)
        self.error_banner.setVisible(False)
        root.addWidget(self.error_banner)

        self.apply_theme("light")

    def apply_theme(self, theme_name: str) -> None:
        self._theme = theme_name
        p = get_palette(theme_name)
        self.error_icon.setPixmap(render_svg_pixmap("alert", color=p["danger"], size=20))

    def set_action_label(self, label: str) -> None:
        self.action_btn.setText(label)

    def set_busy(self, busy: bool, status: str = "Procesando...") -> None:
        self.action_btn.setEnabled(not busy)
        self.cancel_btn.setVisible(busy)
        self.progress_bar.setVisible(busy)
        self.status_label.setVisible(busy)
        if busy:
            self.error_banner.setVisible(False)
            self.progress_bar.setValue(0)
            self.status_label.setText(status)

    def update_progress(self, percent: int, message: str) -> None:
        self.progress_bar.setVisible(True)
        self.status_label.setVisible(True)
        self.progress_bar.setValue(max(0, min(100, percent)))
        self.status_label.setText(message)

    def show_error(self, message: str) -> None:
        self.set_busy(False)
        self.error_text.setText(message)
        self.error_banner.setVisible(True)

    def clear_status(self) -> None:
        self.error_banner.setVisible(False)
        self.progress_bar.setVisible(False)
        self.status_label.setVisible(False)
        self.progress_bar.setValue(0)
        self.status_label.setText("")
