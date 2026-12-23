"""Zona de arrastrar y soltar archivos con lista reordenable y soporte de rangos por fila."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.icons import render_svg_icon
from app.ui.theme import get_palette
from app.utils.files import format_bytes


@dataclass(slots=True)
class SelectedFileEntry:
    """Archivo seleccionado con rango opcional (para Unir PDF avanzado)."""

    path: Path
    page_range: str = ""


class _FileRowWidget(QWidget):
    """Fila visual dentro de la lista de archivos con nombre, peso y rango opcional."""

    range_changed = Signal(str)

    def __init__(
        self,
        path: Path,
        *,
        show_range: bool = False,
        page_range: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.path = path
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(10)

        name_col = QVBoxLayout()
        name_col.setSpacing(1)
        self.name_label = QLabel(path.name)
        self.name_label.setStyleSheet("font-weight: 600;")
        size_txt = format_bytes(path.stat().st_size) if path.exists() else "No encontrado"
        self.meta_label = QLabel(f"{size_txt}  •  {path.parent}")
        self.meta_label.setObjectName("MutedLabel")
        name_col.addWidget(self.name_label)
        name_col.addWidget(self.meta_label)
        layout.addLayout(name_col, 1)

        self.range_edit = QLineEdit(page_range)
        self.range_edit.setPlaceholderText("Rango ej. 1-3, 5")
        self.range_edit.setFixedWidth(135)
        self.range_edit.setToolTip("Opcional: páginas a incluir de este archivo (vacío = todas).")
        self.range_edit.setVisible(show_range)
        self.range_edit.textChanged.connect(self.range_changed.emit)
        layout.addWidget(self.range_edit)


class DropZoneWidget(QWidget):
    """Widget drag-and-drop con botón selector y lista reordenable."""

    files_changed = Signal(list)  # list[Path]

    def __init__(
        self,
        *,
        multiple: bool = True,
        allowed_extensions: set[str] | None = None,
        file_filter: str = "Archivos PDF (*.pdf)",
        prompt_text: str = "Arrastra tus archivos aquí o haz clic para seleccionarlos",
        allow_reorder: bool = True,
        show_range_input: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._multiple = multiple
        self._allowed = {ext.lower() for ext in (allowed_extensions or {".pdf"})}
        self._file_filter = file_filter
        self._allow_reorder = allow_reorder and multiple
        self._show_range_input = show_range_input
        self._ranges_by_path: dict[str, str] = {}
        self._theme = "light"
        self._last_dir = ""

        self.setAcceptDrops(True)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # Área punteada de drop
        self.drop_frame = QFrame()
        self.drop_frame.setObjectName("DropZone")
        self.drop_frame.setProperty("dragOver", False)
        drop_layout = QHBoxLayout(self.drop_frame)
        drop_layout.setContentsMargins(18, 16, 18, 16)
        drop_layout.setSpacing(14)

        self.icon_label = QLabel()
        self.icon_label.setFixedSize(36, 36)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.prompt_label = QLabel(prompt_text)
        self.prompt_label.setStyleSheet("font-weight: 600; font-size: 13px;")
        exts_display = ", ".join(sorted(e.upper().lstrip(".") for e in self._allowed))
        hint_mode = "Puedes agregar varios y arrastrarlos para cambiar el orden." if self._allow_reorder else "100% procesado en tu equipo, sin subir nada a internet."
        self.sub_label = QLabel(f"Formatos: {exts_display}. {hint_mode}")
        self.sub_label.setObjectName("MutedLabel")
        text_col.addWidget(self.prompt_label)
        text_col.addWidget(self.sub_label)

        self.browse_btn = QPushButton("Seleccionar archivos" if multiple else "Seleccionar archivo")
        self.browse_btn.setObjectName("SecondaryButton")
        self.browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_btn.clicked.connect(self._open_dialog)

        drop_layout.addWidget(self.icon_label)
        drop_layout.addLayout(text_col, 1)
        drop_layout.addWidget(self.browse_btn)
        root.addWidget(self.drop_frame)

        # Lista de archivos seleccionados
        self.list_widget = QListWidget()
        self.list_widget.setMinimumHeight(80 if not multiple else 130)
        self.list_widget.setMaximumHeight(180 if not multiple else 240)
        self.list_widget.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        if self._allow_reorder:
            self.list_widget.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
            self.list_widget.setDefaultDropAction(Qt.DropAction.MoveAction)
            self.list_widget.model().rowsMoved.connect(lambda *_: self._emit_changed())
        self.list_widget.setVisible(False)
        root.addWidget(self.list_widget)

        # Barra de acciones de la lista
        self.actions_bar = QHBoxLayout()
        self.count_label = QLabel("0 archivos seleccionados")
        self.count_label.setObjectName("MutedLabel")

        self.up_btn = QPushButton("Subir")
        self.up_btn.setObjectName("GhostButton")
        self.up_btn.clicked.connect(self._move_up)
        self.up_btn.setVisible(self._allow_reorder)

        self.down_btn = QPushButton("Bajar")
        self.down_btn.setObjectName("GhostButton")
        self.down_btn.clicked.connect(self._move_down)
        self.down_btn.setVisible(self._allow_reorder)

        self.remove_btn = QPushButton("Quitar")
        self.remove_btn.setObjectName("GhostButton")
        self.remove_btn.clicked.connect(self._remove_selected)

        self.clear_btn = QPushButton("Vaciar lista")
        self.clear_btn.setObjectName("GhostButton")
        self.clear_btn.clicked.connect(self.clear)

        self.actions_bar.addWidget(self.count_label, 1)
        self.actions_bar.addWidget(self.up_btn)
        self.actions_bar.addWidget(self.down_btn)
        self.actions_bar.addWidget(self.remove_btn)
        self.actions_bar.addWidget(self.clear_btn)
        self.actions_container = QWidget()
        self.actions_container.setLayout(self.actions_bar)
        self.actions_container.setVisible(False)
        root.addWidget(self.actions_container)

        self.apply_theme("light")

    def apply_theme(self, theme_name: str) -> None:
        self._theme = theme_name
        p = get_palette(theme_name)
        from app.ui.icons import render_svg_pixmap

        self.icon_label.setPixmap(render_svg_pixmap("upload", color=p["primary"], size=28))
        self.up_btn.setIcon(render_svg_icon("arrow_up", color=p["text_muted"], size=16))
        self.down_btn.setIcon(render_svg_icon("arrow_down", color=p["text_muted"], size=16))
        self.remove_btn.setIcon(render_svg_icon("trash", color=p["danger"], size=16))
        self.browse_btn.setIcon(render_svg_icon("folder", color=p["text"], size=16))

    def set_last_dir(self, path: str) -> None:
        self._last_dir = path

    def set_range_inputs_visible(self, visible: bool) -> None:
        self._show_range_input = visible
        for idx in range(self.list_widget.count()):
            item = self.list_widget.item(idx)
            widget = self.list_widget.itemWidget(item)
            if isinstance(widget, _FileRowWidget):
                widget.range_edit.setVisible(visible)

    def _open_dialog(self) -> None:
        start_dir = self._last_dir or str(Path.home())
        if self._multiple:
            paths, _ = QFileDialog.getOpenFileNames(
                self,
                "Seleccionar archivos",
                start_dir,
                self._file_filter,
            )
            if paths:
                self._last_dir = str(Path(paths[0]).parent)
                self.add_paths([Path(p) for p in paths])
        else:
            path, _ = QFileDialog.getOpenFileName(
                self,
                "Seleccionar archivo",
                start_dir,
                self._file_filter,
            )
            if path:
                self._last_dir = str(Path(path).parent)
                self.set_paths([Path(path)])

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # type: ignore[override]
        if event.mimeData().hasUrls():
            valid = any(
                Path(url.toLocalFile()).suffix.lower() in self._allowed
                for url in event.mimeData().urls()
                if url.isLocalFile()
            )
            if valid:
                event.acceptProposedAction()
                self.drop_frame.setProperty("dragOver", True)
                self.drop_frame.style().polish(self.drop_frame)
                return
        event.ignore()

    def dragLeaveEvent(self, _event) -> None:  # type: ignore[override]
        self.drop_frame.setProperty("dragOver", False)
        self.drop_frame.style().polish(self.drop_frame)

    def dropEvent(self, event: QDropEvent) -> None:  # type: ignore[override]
        self.drop_frame.setProperty("dragOver", False)
        self.drop_frame.style().polish(self.drop_frame)
        paths: list[Path] = []
        for url in event.mimeData().urls():
            if url.isLocalFile():
                p = Path(url.toLocalFile())
                if p.is_file() and p.suffix.lower() in self._allowed:
                    paths.append(p)
        if paths:
            self._last_dir = str(paths[0].parent)
            if self._multiple:
                self.add_paths(paths)
            else:
                self.set_paths([paths[0]])
            event.acceptProposedAction()
        else:
            event.ignore()

    def _append_row(self, path: Path) -> None:
        item = QListWidgetItem(self.list_widget)
        item.setData(Qt.ItemDataRole.UserRole, str(path))
        row_widget = _FileRowWidget(
            path,
            show_range=self._show_range_input,
            page_range=self._ranges_by_path.get(str(path), ""),
        )
        row_widget.range_changed.connect(
            lambda txt, key=str(path): self._ranges_by_path.__setitem__(key, txt)
        )
        item.setSizeHint(row_widget.sizeHint().expandedTo(row_widget.minimumSizeHint()))
        self.list_widget.addItem(item)
        self.list_widget.setItemWidget(item, row_widget)

    def set_paths(self, paths: list[Path]) -> None:
        self.list_widget.clear()
        self._ranges_by_path.clear()
        for p in paths[: (None if self._multiple else 1)]:
            self._append_row(Path(p))
        self._update_visibility()
        self._emit_changed()

    def add_paths(self, paths: list[Path]) -> None:
        existing = {str(p) for p in self.get_paths()}
        if not self._multiple:
            self.set_paths(paths[:1])
            return
        added = False
        for p in paths:
            path_obj = Path(p)
            if str(path_obj) not in existing and path_obj.suffix.lower() in self._allowed:
                self._append_row(path_obj)
                existing.add(str(path_obj))
                added = True
        if added:
            self._update_visibility()
            self._emit_changed()

    def get_paths(self) -> list[Path]:
        result: list[Path] = []
        for idx in range(self.list_widget.count()):
            item = self.list_widget.item(idx)
            raw = item.data(Qt.ItemDataRole.UserRole)
            if raw:
                result.append(Path(raw))
        return result

    def get_entries(self) -> list[SelectedFileEntry]:
        entries: list[SelectedFileEntry] = []
        for idx in range(self.list_widget.count()):
            item = self.list_widget.item(idx)
            raw = str(item.data(Qt.ItemDataRole.UserRole))
            widget = self.list_widget.itemWidget(item)
            page_range = widget.range_edit.text().strip() if isinstance(widget, _FileRowWidget) else self._ranges_by_path.get(raw, "").strip()
            entries.append(SelectedFileEntry(path=Path(raw), page_range=page_range))
        return entries

    def _move_up(self) -> None:
        row = self.list_widget.currentRow()
        if row <= 0:
            return
        paths = self.get_paths()
        paths[row - 1], paths[row] = paths[row], paths[row - 1]
        self._rebuild_preserving_ranges(paths, select_row=row - 1)

    def _move_down(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0 or row >= self.list_widget.count() - 1:
            return
        paths = self.get_paths()
        paths[row + 1], paths[row] = paths[row], paths[row + 1]
        self._rebuild_preserving_ranges(paths, select_row=row + 1)

    def _rebuild_preserving_ranges(self, paths: list[Path], select_row: int) -> None:
        saved_ranges = {str(e.path): e.page_range for e in self.get_entries()}
        self.list_widget.clear()
        self._ranges_by_path = saved_ranges
        for p in paths:
            self._append_row(p)
        self.list_widget.setCurrentRow(select_row)
        self._emit_changed()

    def _remove_selected(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0:
            return
        item = self.list_widget.takeItem(row)
        if item is not None:
            key = str(item.data(Qt.ItemDataRole.UserRole))
            self._ranges_by_path.pop(key, None)
        self._update_visibility()
        self._emit_changed()

    def clear(self) -> None:
        self.list_widget.clear()
        self._ranges_by_path.clear()
        self._update_visibility()
        self._emit_changed()

    def _update_visibility(self) -> None:
        count = self.list_widget.count()
        self.list_widget.setVisible(count > 0)
        self.actions_container.setVisible(count > 0)
        label = "1 archivo seleccionado" if count == 1 else f"{count} archivos seleccionados"
        self.count_label.setText(label)

    def _emit_changed(self) -> None:
        self.files_changed.emit(self.get_paths())
