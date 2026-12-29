"""Pruebas de UI PySide6 (modo offscreen) y workers en segundo plano."""

from __future__ import annotations

import os
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from app.core.exceptions import OperationCancelledError
from app.ui.catalog import TOOLS
from app.ui.main_window import MainWindow
from app.ui.tools.security_views import CleanMetadataView
from app.utils.config import AppConfig
from app.workers.task_runner import TaskManager


def _get_app() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    assert isinstance(app, QApplication)
    return app


def test_main_window_navigation_search_theme_and_modes(tmp_path: Path, multipage_pdf: Path) -> None:
    app = _get_app()
    cfg = AppConfig.load(tmp_path / "config.json")
    win = MainWindow(config=cfg)

    # Cambiar entre todas las herramientas y alternar Modo Avanzado
    for spec in TOOLS:
        view = win.open_tool(spec.id)
        app.processEvents()
        if view.advanced_panel is not None:
            assert view.is_advanced() is False
            view.set_advanced_mode(True)
            assert view.is_advanced() is True
            view.set_advanced_mode(False)

    # Verificar tabla de inspección de metadatos al cargar un PDF
    meta_view = win.open_tool("metadata")
    assert isinstance(meta_view, CleanMetadataView)
    meta_view.drop_zone.set_paths([multipage_pdf])
    app.processEvents()
    assert meta_view.table.rowCount() >= 8
    assert meta_view.table.item(1, 1).text() == "Equipo PDFZERO"

    # Buscador instantáneo en barra lateral
    win.search_input.setText("comprimir")
    app.processEvents()
    assert not win._nav_buttons["compress"].isHidden()
    assert win._nav_buttons["merge"].isHidden()
    win.search_input.clear()
    app.processEvents()

    # Tema claro <-> oscuro
    assert win.config.theme == "light"
    win.toggle_theme()
    assert win.config.theme == "dark"
    win.toggle_theme()
    assert win.config.theme == "light"

    # Recientes persistentes
    win.config.add_recent_tool("compress")
    win.refresh_recents()
    assert "compress" in win.config.recent_tools
    reloaded = AppConfig.load(tmp_path / "config.json")
    assert "compress" in reloaded.recent_tools

    win.close()


def test_task_manager_progress_and_cancel() -> None:
    _get_app()
    mgr = TaskManager()

    # 1. Progreso y resultado
    progress_events: list[int] = []
    finished_values: list[object] = []
    done_ok = False
    loop = QEventLoop()

    def _ok_task(progress_cb, cancel_check, temp_dir):
        progress_cb(50, "Mitad")
        assert temp_dir.exists()
        progress_cb(100, "Listo")
        return "OK_RESULT"

    def _on_ok(val):
        nonlocal done_ok
        finished_values.append(val)
        done_ok = True
        loop.quit()

    mgr.submit(
        _ok_task,
        task_prefix="ut_ok",
        on_progress=lambda pct, _msg: progress_events.append(pct),
        on_finished=_on_ok,
    )
    QTimer.singleShot(5000, loop.quit)
    if not done_ok:
        loop.exec()
    assert done_ok is True
    assert 50 in progress_events and 100 in progress_events
    assert finished_values == ["OK_RESULT"]

    # 2. Cancelación
    cancelled_flag: list[bool] = []
    done_cancel = False
    loop2 = QEventLoop()

    def _slow_task(progress_cb, cancel_check, temp_dir):
        for _ in range(50):
            if cancel_check():
                raise OperationCancelledError("Cancelado")
            time.sleep(0.01)
        return "NO"

    def _on_cancel():
        nonlocal done_cancel
        cancelled_flag.append(True)
        done_cancel = True
        loop2.quit()

    token = mgr.submit(
        _slow_task,
        task_prefix="ut_cancel",
        on_cancelled=_on_cancel,
    )
    token.cancel()
    QTimer.singleShot(5000, loop2.quit)
    if not done_cancel:
        loop2.exec()
    assert done_cancel is True
    assert cancelled_flag == [True]
    assert mgr.wait_for_done(2000)


def test_thumbnail_grid_reorder_insert_between_and_edge_zones() -> None:
    import io
    from PIL import Image
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QListWidget
    from app.ui.widgets.thumbnail_grid import ThumbnailGridWidget

    app = _get_app()
    widget = ThumbnailGridWidget()
    widget.resize(760, 480)
    widget.show()

    thumbs: list[bytes] = []
    for color in ((220, 60, 60), (60, 180, 90), (60, 110, 220), (220, 170, 50)):
        buf = io.BytesIO()
        Image.new("RGB", (120, 160), color).save(buf, format="PNG")
        thumbs.append(buf.getvalue())

    widget.load_thumbnails(thumbs)
    app.processEvents()

    # 1. Evita la regresión de Movement.Snap que dejaba huecos grandes al final.
    assert widget.grid.movement() == QListWidget.Movement.Static

    r0 = widget.grid.visualItemRect(widget.grid.item(0))
    r1 = widget.grid.visualItemRect(widget.grid.item(1))
    r3 = widget.grid.visualItemRect(widget.grid.item(3))

    # 2. Detección precisa al inicio (izquierda de pág. 1).
    idx_start, line_start = widget.grid.compute_drop_target(QPoint(max(0, r0.left() + 5), r0.center().y()))
    assert idx_start == 0
    assert line_start is not None

    # 3. Detección precisa entre pág. 1 y pág. 2.
    between_x = (r0.right() + r1.left()) // 2
    idx_mid, line_mid = widget.grid.compute_drop_target(QPoint(between_x, r0.center().y()))
    assert idx_mid == 1
    assert line_mid is not None
    assert r0.right() - 8 <= line_mid.center().x() <= r1.left() + 8

    # 4. Soltar muy a la derecha / abajo inserta justo pegado tras la última página.
    idx_end, line_end = widget.grid.compute_drop_target(QPoint(740, r3.center().y() + 80))
    assert idx_end == 4
    assert line_end is not None
    assert abs(line_end.left() - r3.right()) <= 16

    # 5. Insertar pág. 3 entre pág. 1 y pág. 2.
    widget.move_rows([2], 1)
    assert [op.page_index for op in widget.get_operations()] == [0, 2, 1, 3]
    assert "#2" in widget.grid.item(1).text()

    # 6. Zonas de color: Enviar al inicio / Enviar al final (con selección).
    widget.grid.clearSelection()
    widget.grid.item(3).setSelected(True)
    widget.move_selected_to_start()
    assert [op.page_index for op in widget.get_operations()] == [3, 0, 2, 1]

    widget.grid.clearSelection()
    widget.grid.item(0).setSelected(True)
    widget.move_selected_to_end()
    assert [op.page_index for op in widget.get_operations()] == [0, 2, 1, 3]

    # 7. Reordenamiento múltiple y restablecimiento (desde [0, 2, 1, 3], mover filas 0 y 2 -> [2, 3, 0, 1]).
    widget.move_rows([0, 2], 4)
    assert [op.page_index for op in widget.get_operations()] == [2, 3, 0, 1]

    widget.reset_all()
    assert [op.page_index for op in widget.get_operations()] == [0, 1, 2, 3]

    widget.close()

