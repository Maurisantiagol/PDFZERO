"""Gestión segura de directorios temporales aislados por sesión."""

from __future__ import annotations

import atexit
import os
import shutil
import tempfile
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


class SessionTempManager:
    """Aísla todos los archivos temporales en un directorio único de sesión."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self._lock = threading.Lock()
        self._base_dir = Path(base_dir) if base_dir is not None else Path(tempfile.gettempdir())
        self._session_dir: Path | None = None
        self._active_dirs: set[Path] = set()
        atexit.register(self.cleanup_all)

    @property
    def session_dir(self) -> Path:
        with self._lock:
            if self._session_dir is None or not self._session_dir.exists():
                self._base_dir.mkdir(parents=True, exist_ok=True)
                name = f"LocalPDF_session_{os.getpid()}_{uuid.uuid4().hex[:8]}"
                self._session_dir = self._base_dir / name
                self._session_dir.mkdir(parents=True, exist_ok=True)
            return self._session_dir

    def create_task_dir(self, prefix: str = "task") -> Path:
        """Crea un subdirectorio temporal exclusivo para una operación."""
        safe_prefix = "".join(ch for ch in prefix if ch.isalnum() or ch in ("_", "-")) or "task"
        root = self.session_dir
        with self._lock:
            path = root / f"{safe_prefix}_{uuid.uuid4().hex[:10]}"
            path.mkdir(parents=True, exist_ok=True)
            self._active_dirs.add(path)
            return path

    def cleanup_dir(self, path: Path | None) -> None:
        """Elimina un directorio temporal específico ignorando errores si ya no existe."""
        if path is None:
            return
        target = Path(path)
        with self._lock:
            self._active_dirs.discard(target)
        shutil.rmtree(target, ignore_errors=True)

    @contextmanager
    def task_temp_dir(self, prefix: str = "task") -> Iterator[Path]:
        """Context manager que garantiza la limpieza al terminar la tarea."""
        task_dir = self.create_task_dir(prefix)
        try:
            yield task_dir
        finally:
            self.cleanup_dir(task_dir)

    def cleanup_all(self) -> None:
        """Elimina por completo el directorio temporal de la sesión actual."""
        with self._lock:
            dirs_to_remove = list(self._active_dirs)
            self._active_dirs.clear()
            session = self._session_dir
            self._session_dir = None

        for d in dirs_to_remove:
            shutil.rmtree(d, ignore_errors=True)
        if session is not None:
            shutil.rmtree(session, ignore_errors=True)


_DEFAULT_MANAGER: SessionTempManager | None = None
_DEFAULT_LOCK = threading.Lock()


def get_session_temp_manager() -> SessionTempManager:
    """Obtiene el administrador temporal global de la sesión."""
    global _DEFAULT_MANAGER
    with _DEFAULT_LOCK:
        if _DEFAULT_MANAGER is None:
            _DEFAULT_MANAGER = SessionTempManager()
        return _DEFAULT_MANAGER
