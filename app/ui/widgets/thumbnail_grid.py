"""Cuadrícula visual interactiva de miniaturas PDF con inserción precisa y zonas inicio/final."""

from __future__ import annotations

import json

from PySide6.QtCore import QMimeData, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QDrag,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QFont,
    QIcon,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPixmap,
    QTransform,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.types import PageOperation
from app.ui.icons import render_svg_icon, render_svg_pixmap
from app.ui.theme import get_palette

MIME_PAGES = "application/x-pdfzero-pages"


def _parse_mime_rows(mime_data: QMimeData | None) -> list[int]:
    if mime_data is None or not mime_data.hasFormat(MIME_PAGES):
        return []
    try:
        raw = bytes(mime_data.data(MIME_PAGES)).decode("utf-8")
        data = json.loads(raw)
        if isinstance(data, list):
            return sorted({int(i) for i in data if isinstance(i, int) and i >= 0})
    except (ValueError, TypeError, UnicodeDecodeError):
        return []
    return []


class _EdgeDropZone(QFrame):
    """Zona de color para soltar (o hacer clic) y enviar páginas al inicio o al final."""

    pages_dropped = Signal(list)  # list[int]
    zone_clicked = Signal()

    def __init__(self, target: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.target = target  # "start" | "end"
        self._theme = "light"
        self._drag_active = False
        self._hovered = False

        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(40)
        self.setMaximumHeight(44)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 6, 14, 6)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.icon_label = QLabel()
        self.icon_label.setFixedSize(18, 18)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.text_label = QLabel()
        self.text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(self.icon_label)
        layout.addWidget(self.text_label)

        self._refresh_style()

    def _accent_colors(self) -> tuple[str, str, str]:
        # (accent_solid, soft_bg, active_bg)
        if self.target == "start":
            if self._theme == "dark":
                return "#3B82F6", "rgba(59, 130, 246, 0.14)", "rgba(59, 130, 246, 0.28)"
            return "#2563EB", "#EFF6FF", "#DBEAFE"
        if self._theme == "dark":
            return "#10B981", "rgba(16, 185, 129, 0.14)", "rgba(16, 185, 129, 0.28)"
        return "#059669", "#ECFDF5", "#D1FAE5"

    def _refresh_style(self) -> None:
        accent, soft_bg, active_bg = self._accent_colors()
        icon_name = "arrow_up" if self.target == "start" else "arrow_down"

        if self._hovered:
            bg = accent
            border = f"2px solid {accent}"
            fg = "#FFFFFF"
            msg = (
                "Suelta aquí para enviar al INICIO"
                if self.target == "start"
                else "Suelta aquí para enviar al FINAL"
            )
            icon_color = "#FFFFFF"
        elif self._drag_active:
            bg = active_bg
            border = f"2px dashed {accent}"
            fg = accent
            msg = (
                "Suelta aquí para enviar al INICIO"
                if self.target == "start"
                else "Suelta aquí para enviar al FINAL"
            )
            icon_color = accent
        else:
            bg = soft_bg
            border = f"1.5px dashed {accent}"
            fg = accent
            msg = (
                "Enviar al inicio  —  arrastra páginas aquí o haz clic"
                if self.target == "start"
                else "Enviar al final  —  arrastra páginas aquí o haz clic"
            )
            icon_color = accent

        self.setStyleSheet(
            f"QFrame {{ background-color: {bg}; border: {border}; border-radius: 10px; }}"
            f"QLabel {{ background: transparent; border: none; color: {fg}; font-weight: 700; font-size: 12.5px; }}"
        )
        self.text_label.setText(msg)
        self.icon_label.setPixmap(render_svg_pixmap(icon_name, color=icon_color, size=16))

    def apply_theme(self, theme_name: str) -> None:
        self._theme = theme_name
        self._refresh_style()

    def set_drag_active(self, active: bool) -> None:
        if self._drag_active != active:
            self._drag_active = active
            if not active:
                self._hovered = False
            self._refresh_style()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # type: ignore[override]
        if _parse_mime_rows(event.mimeData()):
            self._hovered = True
            self._refresh_style()
            event.acceptProposedAction()
            return
        event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:  # type: ignore[override]
        if _parse_mime_rows(event.mimeData()):
            event.acceptProposedAction()
            return
        event.ignore()

    def dragLeaveEvent(self, _event: QDragLeaveEvent) -> None:  # type: ignore[override]
        self._hovered = False
        self._refresh_style()

    def dropEvent(self, event: QDropEvent) -> None:  # type: ignore[override]
        rows = _parse_mime_rows(event.mimeData())
        self._hovered = False
        self._refresh_style()
        if rows:
            self.pages_dropped.emit(rows)
            event.acceptProposedAction()
        else:
            event.ignore()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self.zone_clicked.emit()
        super().mouseReleaseEvent(event)


class _ReorderableThumbnailView(QListWidget):
    """Lista compacta en cuadrícula sin huecos vacíos y con línea vertical de inserción."""

    move_requested = Signal(list, int)  # (source_rows, target_index)
    drag_state_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._drop_line_rect: QRect | None = None
        self._drop_target_index: int | None = None
        self._indicator_color = QColor("#DC2626")

        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setFlow(QListWidget.Flow.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        # Movement.Static mantiene las miniaturas compactas sin dejar huecos al mover.
        self.setMovement(QListWidget.Movement.Static)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(False)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setIconSize(QSize(132, 168))
        self.setGridSize(QSize(156, 208))
        self.setSpacing(10)
        self.setMinimumHeight(250)

    def set_indicator_color(self, hex_color: str) -> None:
        self._indicator_color = QColor(hex_color)
        self.viewport().update()

    def _clear_indicator(self) -> None:
        if self._drop_line_rect is not None or self._drop_target_index is not None:
            self._drop_line_rect = None
            self._drop_target_index = None
            self.viewport().update()

    def _build_drag_pixmap(self, items: list[QListWidgetItem]) -> QPixmap:
        first_icon = items[0].icon()
        base = first_icon.pixmap(QSize(92, 118))
        if base.isNull():
            base = QPixmap(84, 108)
            base.fill(QColor("#E2E8F0"))

        pad = 8
        canvas = QPixmap(base.width() + pad * 2, base.height() + pad * 2)
        canvas.fill(Qt.GlobalColor.transparent)
        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setOpacity(0.92)
        painter.setBrush(QColor("#FFFFFF"))
        painter.setPen(QPen(self._indicator_color, 2))
        painter.drawRoundedRect(pad - 2, pad - 2, base.width() + 4, base.height() + 4, 8, 8)
        painter.drawPixmap(pad, pad, base)

        if len(items) > 1:
            badge_rect = QRect(canvas.width() - 32, 2, 28, 22)
            painter.setOpacity(1.0)
            painter.setBrush(self._indicator_color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(badge_rect, 11, 11)
            font = QFont()
            font.setBold(True)
            font.setPointSize(9)
            painter.setFont(font)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, f"+{len(items)}")
        painter.end()
        return canvas

    def startDrag(self, _supported_actions) -> None:  # type: ignore[override]
        selected_items = self.selectedItems()
        if not selected_items:
            return
        rows = sorted({self.row(it) for it in selected_items if self.row(it) >= 0})
        if not rows:
            return

        mime = QMimeData()
        mime.setData(MIME_PAGES, json.dumps(rows).encode("utf-8"))

        drag = QDrag(self)
        drag.setMimeData(mime)
        preview = self._build_drag_pixmap(selected_items)
        drag.setPixmap(preview)
        drag.setHotSpot(QPoint(preview.width() // 2, preview.height() // 2))

        self.drag_state_changed.emit(True)
        try:
            drag.exec(Qt.DropAction.MoveAction)
        finally:
            self._clear_indicator()
            self.drag_state_changed.emit(False)

    def _group_visual_rows(self) -> list[list[tuple[int, QRect]]]:
        """Agrupa miniaturas por fila visual según su posición vertical real."""
        entries: list[tuple[int, QRect]] = []
        for idx in range(self.count()):
            rect = self.visualItemRect(self.item(idx))
            if not rect.isValid() or rect.isEmpty():
                continue
            entries.append((idx, rect))
        if not entries:
            return []

        rows: list[list[tuple[int, QRect]]] = []
        for entry in entries:
            _idx, rect = entry
            if not rows:
                rows.append([entry])
                continue
            last_row = rows[-1]
            row_center_y = last_row[0][1].center().y()
            if abs(rect.center().y() - row_center_y) <= max(24, rect.height() // 3):
                last_row.append(entry)
            else:
                rows.append([entry])

        for row in rows:
            row.sort(key=lambda pair: pair[1].left())
        return rows

    def compute_drop_target(self, pos: QPoint) -> tuple[int, QRect | None]:
        """Calcula el índice exacto de inserción y la línea vertical para `pos` (coords de viewport)."""
        total = self.count()
        if total == 0:
            return 0, None

        visual_rows = self._group_visual_rows()
        if not visual_rows:
            return total, None

        # Elegir la fila visual más cercana en Y (permite soltar debajo del contenido).
        best_row = min(
            visual_rows,
            key=lambda r: abs(pos.y() - r[0][1].center().y()),
        )

        # Si el cursor está dentro/antes de algún elemento de la fila, insertar justo a su izquierda.
        bar_w = 4
        for pos_in_row, (item_row, rect) in enumerate(best_row):
            if pos.x() < rect.center().x():
                if pos_in_row == 0:
                    line_x = max(2, rect.left() - 6)
                else:
                    prev_rect = best_row[pos_in_row - 1][1]
                    line_x = (prev_rect.right() + rect.left()) // 2 - bar_w // 2
                bar_top = rect.top() + 4
                bar_h = max(20, rect.height() - 8)
                return item_row, QRect(line_x, bar_top, bar_w, bar_h)

        # Si está a la derecha del último elemento de la fila (o en el espacio vacío derecho/inferior),
        # insertar justo pegado al borde derecho del último elemento de esa fila.
        last_item_row, last_rect = best_row[-1]
        line_x = min(max(2, self.viewport().width() - 6), last_rect.right() + 4)
        bar_top = last_rect.top() + 4
        bar_h = max(20, last_rect.height() - 8)
        return last_item_row + 1, QRect(line_x, bar_top, bar_w, bar_h)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # type: ignore[override]
        if _parse_mime_rows(event.mimeData()):
            event.acceptProposedAction()
            return
        event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:  # type: ignore[override]
        if not _parse_mime_rows(event.mimeData()):
            event.ignore()
            return
        pos = event.position().toPoint()
        target_idx, line_rect = self.compute_drop_target(pos)
        self._drop_target_index = target_idx
        self._drop_line_rect = line_rect
        self.viewport().update()
        event.acceptProposedAction()

    def dragLeaveEvent(self, _event: QDragLeaveEvent) -> None:  # type: ignore[override]
        self._clear_indicator()

    def dropEvent(self, event: QDropEvent) -> None:  # type: ignore[override]
        rows = _parse_mime_rows(event.mimeData())
        pos = event.position().toPoint()
        target_idx, _ = self.compute_drop_target(pos)
        self._clear_indicator()
        if not rows:
            event.ignore()
            return
        self.move_requested.emit(rows, target_idx)
        event.acceptProposedAction()

    def paintEvent(self, event: QPaintEvent) -> None:  # type: ignore[override]
        super().paintEvent(event)
        if self._drop_line_rect is None:
            return
        rect = self._drop_line_rect
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._indicator_color)
        painter.drawRoundedRect(rect, 2, 2)
        cx = rect.center().x()
        cap_r = 5
        painter.drawEllipse(QPoint(cx, rect.top()), cap_r, cap_r)
        painter.drawEllipse(QPoint(cx, rect.bottom()), cap_r, cap_r)
        painter.end()


class ThumbnailGridWidget(QWidget):
    """Muestra miniaturas reales con inserción precisa, zonas inicio/final, rotación y borrado."""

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

        # Zona superior de color: Enviar al inicio
        self.start_zone = _EdgeDropZone("start")
        self.start_zone.pages_dropped.connect(lambda rows: self.move_rows(rows, 0))
        self.start_zone.zone_clicked.connect(self.move_selected_to_start)
        root.addWidget(self.start_zone)

        # Cuadrícula compacta con línea de inserción
        self.grid = _ReorderableThumbnailView()
        self.grid.move_requested.connect(self.move_rows)
        self.grid.drag_state_changed.connect(self._on_drag_state_changed)
        root.addWidget(self.grid, 1)

        # Zona inferior de color: Enviar al final
        self.end_zone = _EdgeDropZone("end")
        self.end_zone.pages_dropped.connect(lambda rows: self.move_rows(rows, self.grid.count()))
        self.end_zone.zone_clicked.connect(self.move_selected_to_end)
        root.addWidget(self.end_zone)

        self.summary_label = QLabel("Carga un PDF para visualizar y organizar sus páginas.")
        self.summary_label.setObjectName("MutedLabel")
        root.addWidget(self.summary_label)

        self.apply_theme("light")

    def _on_drag_state_changed(self, active: bool) -> None:
        self.start_zone.set_drag_active(active)
        self.end_zone.set_drag_active(active)

    def apply_theme(self, theme_name: str) -> None:
        self._theme = theme_name
        p = get_palette(theme_name)
        self.btn_rot_left.setIcon(render_svg_icon("rotate_left", color=p["text"], size=16))
        self.btn_rot_right.setIcon(render_svg_icon("rotate_right", color=p["text"], size=16))
        self.btn_delete.setIcon(render_svg_icon("trash", color=p["danger"], size=16))
        self.btn_reset.setIcon(render_svg_icon("restore", color=p["text_muted"], size=16))
        self.start_zone.apply_theme(theme_name)
        self.end_zone.apply_theme(theme_name)
        self.grid.set_indicator_color(p["primary"])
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
            item.setSizeHint(QSize(148, 200))
            self.grid.addItem(item)
            self._update_item_visual(item)
        self.grid.doItemsLayout()
        self._refresh_summary()

    def clear(self) -> None:
        self.grid.clear()
        self._pixmaps.clear()
        self.summary_label.setText("Carga un PDF para visualizar y organizar sus páginas.")

    def _update_item_visual(self, item: QListWidgetItem) -> None:
        orig_idx = int(item.data(self.ROLE_INDEX))
        current_row = self.grid.row(item)
        rot = int(item.data(self.ROLE_ROTATION)) % 360
        deleted = bool(item.data(self.ROLE_DELETED))

        base = self._pixmaps.get(orig_idx)
        if base is not None and not base.isNull():
            transformed = (
                base.transformed(QTransform().rotate(rot), Qt.TransformationMode.SmoothTransformation)
                if rot
                else base
            )
            scaled = transformed.scaled(
                128,
                164,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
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

        tags: list[str] = []
        if current_row >= 0 and current_row != orig_idx:
            tags.append(f"#{current_row + 1}")
        tags.append(f"Pág. {orig_idx + 1}")
        if rot:
            tags.append(f"{rot}°")
        if deleted:
            tags.append("Eliminada")
        item.setText(" • ".join(tags))

    def _refresh_all_labels(self) -> None:
        for i in range(self.grid.count()):
            self._update_item_visual(self.grid.item(i))

    def move_rows(self, source_rows: list[int], target_index: int) -> None:
        """Mueve una o varias filas al índice exacto `target_index` sin dejar huecos."""
        total = self.grid.count()
        valid_rows = sorted({int(r) for r in source_rows if 0 <= int(r) < total})
        if not valid_rows:
            return

        clamped_target = max(0, min(total, int(target_index)))
        removed_before = sum(1 for r in valid_rows if r < clamped_target)
        adjusted_target = clamped_target - removed_before

        # Extraer ítems en orden inverso para no desplazar índices.
        extracted_rev: list[QListWidgetItem] = []
        for r in reversed(valid_rows):
            item = self.grid.takeItem(r)
            if item is not None:
                extracted_rev.append(item)
        moved_items = list(reversed(extracted_rev))

        # Reinsertar preservando el orden relativo.
        for offset, item in enumerate(moved_items):
            self.grid.insertItem(adjusted_target + offset, item)

        self.grid.clearSelection()
        for item in moved_items:
            item.setSelected(True)

        self.grid.doItemsLayout()
        self._refresh_all_labels()
        self._refresh_summary()

    def move_selected_to_start(self) -> None:
        rows = sorted({self.grid.row(it) for it in self.grid.selectedItems() if self.grid.row(it) >= 0})
        if rows:
            self.move_rows(rows, 0)

    def move_selected_to_end(self) -> None:
        rows = sorted({self.grid.row(it) for it in self.grid.selectedItems() if self.grid.row(it) >= 0})
        if rows:
            self.move_rows(rows, self.grid.count())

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
        items = [self.grid.takeItem(0) for _ in range(self.grid.count())]
        items = [it for it in items if it is not None]
        items.sort(key=lambda it: int(it.data(self.ROLE_INDEX)))
        for it in items:
            it.setData(self.ROLE_ROTATION, 0)
            it.setData(self.ROLE_DELETED, False)
            self.grid.addItem(it)
        self.grid.doItemsLayout()
        self._refresh_all_labels()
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
            f"Total: {total}  •  Conservadas: {active}  •  Eliminadas: {deleted}  •  Rotadas: {rotated}  (arrastra entre páginas o usa las zonas de color)"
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
