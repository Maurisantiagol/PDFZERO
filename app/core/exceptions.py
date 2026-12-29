"""Excepciones de dominio para PDFZERO con mensajes claros en español."""

from __future__ import annotations


class PDFZEROError(Exception):
    """Error base de PDFZERO."""


class InvalidFileError(PDFZEROError):
    """El archivo no existe, está vacío o no coincide con el formato esperado."""


class EncryptedPDFError(PDFZEROError):
    """El PDF está protegido con contraseña o la contraseña proporcionada es incorrecta."""


class CorruptedPDFError(PDFZEROError):
    """El PDF presenta daños estructurales que impiden leerlo correctamente."""


class PageRangeError(PDFZEROError):
    """La expresión de rango de páginas no es válida o excede el documento."""


class OperationCancelledError(PDFZEROError):
    """La operación fue cancelada por la persona usuaria."""


class ProcessingError(PDFZEROError):
    """Ocurrió un error al procesar o guardar el archivo."""
