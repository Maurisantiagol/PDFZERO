"""Motor de procesamiento PDF e imágenes 100% desacoplado de la interfaz."""

from .convert import extract_from_pdf, images_to_pdf, pdf_to_images
from .edit import add_page_numbers, add_watermark
from .exceptions import (
    CorruptedPDFError,
    EncryptedPDFError,
    InvalidFileError,
    LocalPDFError,
    OperationCancelledError,
    PageRangeError,
    ProcessingError,
)
from .optimize import compress_pdf, compress_pdfs_batch, repair_pdf
from .organize import merge_pdfs, organize_pdf, split_pdf
from .page_ranges import parse_multi_ranges, parse_page_range
from .renderer import render_all_thumbnails, render_page_png
from .security import clean_metadata, inspect_metadata, protect_pdf, unlock_pdf
from .types import MergeInput, PDFMetadata, PageOperation, ToolResult

__all__ = [
    "CorruptedPDFError",
    "EncryptedPDFError",
    "InvalidFileError",
    "LocalPDFError",
    "MergeInput",
    "OperationCancelledError",
    "PDFMetadata",
    "PageOperation",
    "PageRangeError",
    "ProcessingError",
    "ToolResult",
    "add_page_numbers",
    "add_watermark",
    "clean_metadata",
    "compress_pdf",
    "compress_pdfs_batch",
    "extract_from_pdf",
    "images_to_pdf",
    "inspect_metadata",
    "merge_pdfs",
    "organize_pdf",
    "parse_multi_ranges",
    "parse_page_range",
    "pdf_to_images",
    "protect_pdf",
    "render_all_thumbnails",
    "render_page_png",
    "repair_pdf",
    "split_pdf",
    "unlock_pdf",
]
