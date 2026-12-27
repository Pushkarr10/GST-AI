"""Document parser registry."""

from __future__ import annotations

from pathlib import Path

from app.core.interfaces import DocumentParser
from app.documents.parsers.docx_parser import DOCXDocumentParser
from app.documents.parsers.pdf_parser import PDFDocumentParser
from app.documents.parsers.text_parser import TextDocumentParser


class ParserRegistry:
    """Maps file extensions and MIME types to registered DocumentParser instances."""

    def __init__(self, parsers: list[DocumentParser] | None = None) -> None:
        self._parsers: list[DocumentParser] = parsers or [
            PDFDocumentParser(),
            DOCXDocumentParser(),
            TextDocumentParser(),
        ]

    def get_parser(self, *, filename: str, mime_type: str | None = None) -> DocumentParser | None:
        ext = Path(filename).suffix.lower()
        for parser in self._parsers:
            if ext in parser.supported_extensions:
                return parser
        if mime_type:
            base_mime = mime_type.split(";", 1)[0].strip().lower()
            for parser in self._parsers:
                if base_mime in parser.supported_mime_types:
                    return parser
        return None


__all__ = [
    "DOCXDocumentParser",
    "PDFDocumentParser",
    "ParserRegistry",
    "TextDocumentParser",
]
