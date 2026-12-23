"""Utilidades transversales de validación, archivos, temporales y configuración."""

from .config import AppConfig
from .files import (
    atomic_output_path,
    build_output_path,
    ensure_unique_path,
    format_bytes,
    open_in_file_manager,
)
from .resources import get_app_icon_path, get_resource_path
from .session_temp import SessionTempManager, get_session_temp_manager
from .validators import ImageInfo, PDFInfo, validate_image, validate_pdf

__all__ = [
    "AppConfig",
    "ImageInfo",
    "PDFInfo",
    "SessionTempManager",
    "atomic_output_path",
    "build_output_path",
    "ensure_unique_path",
    "format_bytes",
    "get_app_icon_path",
    "get_resource_path",
    "get_session_temp_manager",
    "open_in_file_manager",
    "validate_image",
    "validate_pdf",
]
