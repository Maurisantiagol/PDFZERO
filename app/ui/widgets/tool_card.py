"""Tarjeta interactiva de herramienta para la pantalla de inicio."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from app.ui.catalog import ToolSpec
from app.ui.icons import render_svg_pixmap


class ToolCard(QFrame):
    """Tarjeta moderna clicable que abre una herramienta."""

    clicked = Signal(str)

    def __init__(self, spec: ToolSpec, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.spec = spec
        self.setObjectName("ToolCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(112)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(10)

        self.icon_badge = QLabel()
        self.icon_badge.setFixedSize(40, 40)
        self.icon_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_badge.setStyleSheet(
            f"background-color: {spec.accent_color}1A; border-radius: 10px;"
        )
        self.icon_badge.setPixmap(render_svg_pixmap(spec.icon_name, color=spec.accent_color, size=22))

        title = QLabel(spec.name)
        title.setStyleSheet("font-size: 14px; font-weight: 700;")
        title.setWordWrap(True)

        top.addWidget(self.icon_badge)
        top.addWidget(title, 1)
        root.addLayout(top)

        desc = QLabel(spec.short_desc)
        desc.setObjectName("MutedLabel")
        desc.setWordWrap(True)
        root.addWidget(desc, 1)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.spec.id)
        super().mouseReleaseEvent(event)
