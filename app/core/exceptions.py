"""Excepciones de dominio para LocalPDF con mensajes claros en español."""

from __future__ import annotations


class LocalPDFError(Exception):
    """Error base de LocalPDF."""


class InvalidFileError(LocalPDFError):
    """El archivo no existe, está vacío o no coincide con el formato esperado."""


class EncryptedPDFError(LocalPDFError):
    """El PDF está protegido con contraseña o la contraseña proporcionada es incorrecta."""


class CorruptedPDFError(LocalPDFError):
    """El PDF presenta daños estructurales que impiden leerlo correctamente."""


class PageRangeError(LocalPDFError):
    """La expresión de rango de páginas no es válida o excede el documento."""


class OperationCancelledError(LocalPDFError):
    """La operación fue cancelada por la persona usuaria."""


class ProcessingError(LocalPDFError):
    """Ocurrió un error al procesar o guardar el archivo."""
