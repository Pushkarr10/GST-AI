"""Plain text / Markdown parser."""

from __future__ import annotations

from app.core.exceptions import DocumentProcessingError
from app.core.interfaces import DocumentParser
from app.core.schemas import PageText, ParsedDocument


class TextDocumentParser(DocumentParser):
    parser_name = "plain-text"
    supported_extensions = frozenset({".txt", ".md"})
    supported_mime_types = frozenset({"text/plain", "text/markdown"})

    def parse(self, content: bytes, *, filename: str) -> ParsedDocument:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            try:
                text = content.decode("utf-8", errors="replace")
            except Exception as exc:
                raise DocumentProcessingError(f"Failed to decode text file '{filename}'") from exc

        cleaned = text.strip()
        return ParsedDocument(
            pages=[PageText(page_number=1, text=cleaned, needs_ocr=False)],
            full_text=cleaned,
            page_count=1,
            metadata={"filename": filename, "byte_length": len(content)},
            parser_name=self.parser_name,
        )
