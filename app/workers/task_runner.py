"""Motor de tareas en segundo plano basado en QThreadPool y QRunnable."""

from __future__ import annotations

import threading
import traceback
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from app.core.exceptions import LocalPDFError, OperationCancelledError
from app.utils.session_temp import get_session_temp_manager


class CancelToken:
    """Bandera segura entre hilos para solicitar cancelación de una tarea."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    def is_cancelled(self) -> bool:
        return self._event.is_set()


class TaskSignals(QObject):
    """Señales Qt emitidas por un WorkerTask."""

    progress = Signal(int, str)
    finished = Signal(object)
    error = Signal(str)
    cancelled = Signal()


class WorkerTask(QRunnable):
    """Envuelve cualquier operación de app/core con progreso, cancelación y limpieza."""

    def __init__(
        self,
        fn: Callable[..., Any],
        *,
        task_prefix: str = "task",
        cancel_token: CancelToken | None = None,
        use_temp_dir: bool = True,
    ) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self._fn = fn
        self._task_prefix = task_prefix
        self.cancel_token = cancel_token or CancelToken()
        self._use_temp_dir = use_temp_dir
        self.signals = TaskSignals()

    def _emit_progress(self, percent: int, message: str) -> None:
        self.signals.progress.emit(int(percent), str(message))

    def run(self) -> None:
        temp_mgr = get_session_temp_manager()
        try:
            if self.cancel_token.is_cancelled():
                self.signals.cancelled.emit()
                return

            if self._use_temp_dir:
                with temp_mgr.task_temp_dir(self._task_prefix) as task_dir:
                    result = self._fn(
                        progress_cb=self._emit_progress,
                        cancel_check=self.cancel_token.is_cancelled,
                        temp_dir=task_dir,
                    )
            else:
                result = self._fn(
                    progress_cb=self._emit_progress,
                    cancel_check=self.cancel_token.is_cancelled,
                )

            if self.cancel_token.is_cancelled():
                self.signals.cancelled.emit()
            else:
                self.signals.finished.emit(result)
        except OperationCancelledError:
            self.signals.cancelled.emit()
        except LocalPDFError as exc:
            self.signals.error.emit(str(exc))
        except Exception as exc:
            detail = traceback.format_exc(limit=3)
            self.signals.error.emit(f"Error inesperado al procesar el archivo: {exc}\n{detail}")


class TaskManager(QObject):
    """Administra la ejecución en segundo plano usando QThreadPool global."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool.globalInstance()
        self._active_tokens: list[CancelToken] = []
        self._active_signals: dict[int, TaskSignals] = {}

    def submit(
        self,
        fn: Callable[..., Any],
        *,
        task_prefix: str = "task",
        use_temp_dir: bool = True,
        on_progress: Callable[[int, str], None] | None = None,
        on_finished: Callable[[Any], None] | None = None,
        on_error: Callable[[str], None] | None = None,
        on_cancelled: Callable[[], None] | None = None,
    ) -> CancelToken:
        token = CancelToken()
        task = WorkerTask(
            fn,
            task_prefix=task_prefix,
            cancel_token=token,
            use_temp_dir=use_temp_dir,
        )
        sig_id = id(task.signals)
        self._active_tokens.append(token)
        self._active_signals[sig_id] = task.signals

        def _cleanup_token(*_args: Any) -> None:
            if token in self._active_tokens:
                self._active_tokens.remove(token)
            self._active_signals.pop(sig_id, None)

        if on_progress is not None:
            task.signals.progress.connect(on_progress)
        if on_finished is not None:
            task.signals.finished.connect(on_finished)
        if on_error is not None:
            task.signals.error.connect(on_error)
        if on_cancelled is not None:
            task.signals.cancelled.connect(on_cancelled)

        task.signals.finished.connect(_cleanup_token)
        task.signals.error.connect(_cleanup_token)
        task.signals.cancelled.connect(_cleanup_token)

        self._pool.start(task)
        return token

    def cancel_all(self) -> None:
        for token in list(self._active_tokens):
            token.cancel()

    def wait_for_done(self, msecs: int = 5000) -> bool:
        return bool(self._pool.waitForDone(msecs))
