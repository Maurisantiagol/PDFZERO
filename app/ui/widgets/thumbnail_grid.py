"""Cuadrícula visual interactiva de miniaturas PDF con rotación, eliminación y reordenamiento."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap, QTransform
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.types import PageOperation
from app.ui.icons import render_svg_icon
from app.ui.theme import get_palette


class ThumbnailGridWidget(QWidget):
    """Muestra miniaturas reales con drag-and-drop, rotación (90/180/270) y borrado."""

    changed = Signal()

    ROLE_INDEX = Qt.ItemDataRole.UserRole
    ROLE_ROTATION = Qt.ItemDataRole.UserRole + 1
    ROLE_DELETED = Qt.ItemDataRole.UserRole + 2

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._pixmaps: dict[int, QPixmap] = {}
        self._theme = "light"

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        # Barra de herramientas de página
        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)

        self.btn_rot_left = QPushButton("Rotar 270°")
        self.btn_rot_left.setObjectName("SecondaryButton")
        self.btn_rot_left.setToolTip("Rotar 90° a la izquierda (270° horario)")
        self.btn_rot_left.clicked.connect(lambda: self.rotate_selected(270))

        self.btn_rot_right = QPushButton("Rotar 90°")
        self.btn_rot_right.setObjectName("SecondaryButton")
        self.btn_rot_right.clicked.connect(lambda: self.rotate_selected(90))

        self.btn_rot_180 = QPushButton("Rotar 180°")
        self.btn_rot_180.setObjectName("SecondaryButton")
        self.btn_rot_180.clicked.connect(lambda: self.rotate_selected(180))

        self.btn_delete = QPushButton("Eliminar / Restaurar")
        self.btn_delete.setObjectName("SecondaryButton")
        self.btn_delete.clicked.connect(self.toggle_delete_selected)

        self.btn_select_all = QPushButton("Seleccionar todo")
        self.btn_select_all.setObjectName("GhostButton")
        self.btn_select_all.clicked.connect(self._select_all)

        self.btn_reset = QPushButton("Restablecer")
        self.btn_reset.setObjectName("GhostButton")
        self.btn_reset.clicked.connect(self.reset_all)

        toolbar.addWidget(self.btn_rot_left)
        toolbar.addWidget(self.btn_rot_right)
        toolbar.addWidget(self.btn_rot_180)
        toolbar.addWidget(self.btn_delete)
        toolbar.addStretch(1)
        toolbar.addWidget(self.btn_select_all)
        toolbar.addWidget(self.btn_reset)
        root.addLayout(toolbar)

        self.grid = QListWidget()
        self.grid.setViewMode(QListWidget.ViewMode.IconMode)
        self.grid.setFlow(QListWidget.Flow.LeftToRight)
        self.grid.setWrapping(True)
        self.grid.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.grid.setMovement(QListWidget.Movement.Snap)
        self.grid.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.grid.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.grid.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.grid.setIconSize(QSize(136, 176))
        self.grid.setGridSize(QSize(158, 212))
        self.grid.setSpacing(8)
        self.grid.setMinimumHeight(260)
        self.grid.model().rowsMoved.connect(lambda *_: self._refresh_summary())
        root.addWidget(self.grid, 1)

        self.summary_label = QLabel("Carga un PDF para visualizar y organizar sus páginas.")
        self.summary_label.setObjectName("MutedLabel")
        root.addWidget(self.summary_label)

        self.apply_theme("light")

    def apply_theme(self, theme_name: str) -> None:
        self._theme = theme_name
        p = get_palette(theme_name)
        self.btn_rot_left.setIcon(render_svg_icon("rotate_left", color=p["text"], size=16))
        self.btn_rot_right.setIcon(render_svg_icon("rotate_right", color=p["text"], size=16))
        self.btn_delete.setIcon(render_svg_icon("trash", color=p["danger"], size=16))
        self.btn_reset.setIcon(render_svg_icon("restore", color=p["text_muted"], size=16))
        for idx in range(self.grid.count()):
            self._update_item_visual(self.grid.item(idx))

    def load_thumbnails(self, png_list: list[bytes]) -> None:
        self.grid.clear()
        self._pixmaps.clear()
        for idx, data in enumerate(png_list):
            pix = QPixmap()
            pix.loadFromData(data, "PNG")
            self._pixmaps[idx] = pix
            item = QListWidgetItem()
            item.setData(self.ROLE_INDEX, idx)
            item.setData(self.ROLE_ROTATION, 0)
            item.setData(self.ROLE_DELETED, False)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item.setSizeHint(QSize(150, 204))
            self.grid.addItem(item)
            self._update_item_visual(item)
        self._refresh_summary()

    def clear(self) -> None:
        self.grid.clear()
        self._pixmaps.clear()
        self.summary_label.setText("Carga un PDF para visualizar y organizar sus páginas.")

    def _update_item_visual(self, item: QListWidgetItem) -> None:
        idx = int(item.data(self.ROLE_INDEX))
        rot = int(item.data(self.ROLE_ROTATION)) % 360
        deleted = bool(item.data(self.ROLE_DELETED))

        base = self._pixmaps.get(idx)
        if base is not None and not base.isNull():
            transformed = base.transformed(QTransform().rotate(rot), Qt.TransformationMode.SmoothTransformation) if rot else base
            scaled = transformed.scaled(132, 168, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            if deleted:
                overlay = QPixmap(scaled.size())
                overlay.fill(Qt.GlobalColor.transparent)
                painter = QPainter(overlay)
                painter.setOpacity(0.32)
                painter.drawPixmap(0, 0, scaled)
                painter.setOpacity(1.0)
                painter.fillRect(overlay.rect(), QColor(220, 38, 38, 65))
                painter.end()
                item.setIcon(QIcon(overlay))
            else:
                item.setIcon(QIcon(scaled))

        tags: list[str] = [f"Pág. {idx + 1}"]
        if rot:
            tags.append(f"{rot}°")
        if deleted:
            tags.append("Eliminada")
        item.setText(" • ".join(tags))

    def rotate_selected(self, delta_deg: int) -> None:
        selected = self.grid.selectedItems()
        if not selected:
            return
        for item in selected:
            new_rot = (int(item.data(self.ROLE_ROTATION)) + delta_deg) % 360
            item.setData(self.ROLE_ROTATION, new_rot)
            self._update_item_visual(item)
        self._refresh_summary()

    def toggle_delete_selected(self) -> None:
        selected = self.grid.selectedItems()
        if not selected:
            return
        for item in selected:
            cur = bool(item.data(self.ROLE_DELETED))
            item.setData(self.ROLE_DELETED, not cur)
            self._update_item_visual(item)
        self._refresh_summary()

    def _select_all(self) -> None:
        self.grid.selectAll()

    def reset_all(self) -> None:
        items = [self.grid.item(i) for i in range(self.grid.count())]
        items.sort(key=lambda it: int(it.data(self.ROLE_INDEX)))
        self.grid.clear()
        for it in items:
            it.setData(self.ROLE_ROTATION, 0)
            it.setData(self.ROLE_DELETED, False)
            self.grid.addItem(it)
            self._update_item_visual(it)
        self._refresh_summary()

    def _refresh_summary(self) -> None:
        total = self.grid.count()
        active = 0
        deleted = 0
        rotated = 0
        for i in range(total):
            it = self.grid.item(i)
            if bool(it.data(self.ROLE_DELETED)):
                deleted += 1
            else:
                active += 1
            if int(it.data(self.ROLE_ROTATION)) % 360 != 0:
                rotated += 1
        self.summary_label.setText(
            f"Total: {total}  •  Conservadas: {active}  •  Eliminadas: {deleted}  •  Rotadas: {rotated}  (arrastra para reordenar)"
        )
        self.changed.emit()

    def get_operations(self, *, selected_only: bool = False) -> list[PageOperation]:
        ops: list[PageOperation] = []
        selected_set = {id(it) for it in self.grid.selectedItems()}
        for i in range(self.grid.count()):
            it = self.grid.item(i)
            if selected_only:
                if id(it) not in selected_set:
                    continue
            else:
                if bool(it.data(self.ROLE_DELETED)):
                    continue
            ops.append(
                PageOperation(
                    page_index=int(it.data(self.ROLE_INDEX)),
                    rotation=int(it.data(self.ROLE_ROTATION)) % 360,
                )
            )
        return ops
