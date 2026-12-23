"""Configuración local persistente (tema, recientes y carpetas recordadas)."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

MAX_RECENT_TOOLS = 6


def default_config_path() -> Path:
    """Ubicación estándar por sistema operativo para la configuración local."""
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local_app_data) / "LocalPDF" / "config.json"
    xdg_config = os.environ.get("XDG_CONFIG_HOME")
    if xdg_config:
        return Path(xdg_config) / "LocalPDF" / "config.json"
    return Path.home() / ".config" / "LocalPDF" / "config.json"


@dataclass
class AppConfig:
    """Preferencias locales del usuario."""

    theme: str = "light"
    advanced_mode_default: bool = False
    recent_tools: list[str] = field(default_factory=list)
    last_input_dir: str = ""
    last_output_dir: str = ""
    _config_path: Path = field(default_factory=default_config_path, repr=False, compare=False)

    @classmethod
    def load(cls, config_path: Path | None = None) -> "AppConfig":
        """Carga la configuración desde disco o devuelve valores predeterminados."""
        path = Path(config_path) if config_path is not None else default_config_path()
        if not path.exists():
            return cls(_config_path=path)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, ValueError):
            return cls(_config_path=path)

        theme = raw.get("theme", "light")
        if theme not in ("light", "dark"):
            theme = "light"
        recents = raw.get("recent_tools", [])
        if not isinstance(recents, list):
            recents = []
        recents = [str(item) for item in recents[:MAX_RECENT_TOOLS]]

        return cls(
            theme=theme,
            advanced_mode_default=bool(raw.get("advanced_mode_default", False)),
            recent_tools=recents,
            last_input_dir=str(raw.get("last_input_dir", "")),
            last_output_dir=str(raw.get("last_output_dir", "")),
            _config_path=path,
        )

    def save(self) -> None:
        """Persiste la configuración actual en formato JSON UTF-8."""
        payload = {k: v for k, v in asdict(self).items() if not k.startswith("_")}
        self._config_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._config_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._config_path)

    def add_recent_tool(self, tool_id: str) -> None:
        """Registra una herramienta usada recientemente manteniendo el orden más reciente primero."""
        cleaned = [tid for tid in self.recent_tools if tid != tool_id]
        cleaned.insert(0, tool_id)
        self.recent_tools = cleaned[:MAX_RECENT_TOOLS]
        try:
            self.save()
        except OSError:
            pass
