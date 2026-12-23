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
    assert meta_view.table.item(1, 1).text() == "Equipo LocalPDF"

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
