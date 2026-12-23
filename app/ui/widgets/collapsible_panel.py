"""Interruptor estilizado y panel desplegable para el Modo Avanzado."""

from __future__ import annotations

from PySide6.QtCore import QPropertyAnimation, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QAbstractButton, QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget


class ToggleSwitch(QAbstractButton):
    """Interruptor tipo píldora para alternar entre Modo Normal y Modo Avanzado."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(46, 24)
        self._active_color = QColor("#DC2626")
        self._inactive_color = QColor("#94A3B8")

    def set_colors(self, active: str, inactive: str) -> None:
        self._active_color = QColor(active)
        self._inactive_color = QColor(inactive)
        self.update()

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        track = self._active_color if self.isChecked() else self._inactive_color
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width(), self.height(), 12, 12)
        painter.fillPath(path, track)
        knob_x = self.width() - 21 if self.isChecked() else 3
        painter.setBrush(QColor("#FFFFFF"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(knob_x, 3, 18, 18)
        painter.end()


class CollapsibleAdvancedPanel(QWidget):
    """Contenedor con interruptor 'Modo Avanzado' que despliega u oculta controles extra."""

    toggled = Signal(bool)

    def __init__(self, title: str = "Modo Avanzado", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(8)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(10)

        self.switch = ToggleSwitch()
        self.switch.toggled.connect(self._on_toggled)

        self.label_normal = QLabel("Modo Normal")
        self.label_normal.setObjectName("MutedLabel")
        self.label_adv = QLabel(title)
        self.label_adv.setStyleSheet("font-weight: 700;")

        self.hint = QLabel("Opciones precisas de DPI, rangos, calidad y permisos")
        self.hint.setObjectName("MutedLabel")

        header_row.addWidget(self.label_normal)
        header_row.addWidget(self.switch)
        header_row.addWidget(self.label_adv)
        header_row.addSpacing(6)
        header_row.addWidget(self.hint, 1)
        layout.addLayout(header_row)

        self.panel = QFrame()
        self.panel.setObjectName("AdvancedPanel")
        self.content_layout = QVBoxLayout(self.panel)
        self.content_layout.setContentsMargins(14, 12, 14, 12)
        self.content_layout.setSpacing(10)
        self.panel.setVisible(False)
        layout.addWidget(self.panel)

    def _on_toggled(self, checked: bool) -> None:
        self.panel.setVisible(checked)
        self.toggled.emit(checked)

    def is_advanced(self) -> bool:
        return self.switch.isChecked()

    def set_advanced(self, enabled: bool) -> None:
        self.switch.setChecked(enabled)
        self.panel.setVisible(enabled)

    def set_theme_colors(self, primary: str, inactive: str) -> None:
        self.switch.set_colors(primary, inactive)
