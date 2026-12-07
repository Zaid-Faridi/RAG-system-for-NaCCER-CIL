"""
CMPDI FORM-I Document Parser Package

This package provides functionality to parse CMPDI FORM-I proposal documents,
extracting sections, tables, and images from PDF files.
"""

from .parser import (
    process_cmpdi_document,
    load_pdf,
    extract_sections,
    assemble_output,
    print_summary,
    # Configuration constants
    CMPDI_SECTIONS,
    VALID_SECTION_IDS,
    SECTION_KEYWORDS,
    SECTIONS_WITH_TABLES,
    SECTIONS_WITH_IMAGES,
)
from .document_parser_service import DocumentParserService

__all__ = [
    'process_cmpdi_document',
    'load_pdf',
    'extract_sections',
    'assemble_output',
    'print_summary',
    'CMPDI_SECTIONS',
    'VALID_SECTION_IDS',
    'SECTION_KEYWORDS',
    'SECTIONS_WITH_TABLES',
    'SECTIONS_WITH_IMAGES',
    'DocumentParserService',
]

