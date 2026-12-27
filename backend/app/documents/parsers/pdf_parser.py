"""PDF parser using PyMuPDF (fitz) with scanned-page detection."""

from __future__ import annotations

import pymupdf

from app.core.exceptions import DocumentProcessingError
from app.core.interfaces import DocumentParser
from app.core.schemas import PageText, ParsedDocument

MIN_TEXT_CHARS_FOR_NATIVE_PAGE = 25


class PDFDocumentParser(DocumentParser):
    parser_name = "pymupdf"
    supported_extensions = frozenset({".pdf"})
    supported_mime_types = frozenset({"application/pdf"})

    def parse(self, content: bytes, *, filename: str) -> ParsedDocument:
        try:
            doc = pymupdf.open(stream=content, filetype="pdf")
        except Exception as exc:
            raise DocumentProcessingError(
                f"Failed to open PDF '{filename}': {type(exc).__name__}"
            ) from exc

        pages: list[PageText] = []
        try:
            for idx in range(len(doc)):
                page = doc.load_page(idx)
                raw_text = (page.get_text("text") or "").strip()
                needs_ocr = len(raw_text) < MIN_TEXT_CHARS_FOR_NATIVE_PAGE
                pages.append(
                    PageText(
                        page_number=idx + 1,
                        text=raw_text,
                        needs_ocr=needs_ocr,
                        metadata={
                            "width": round(float(page.rect.width), 2),
                            "height": round(float(page.rect.height), 2),
                            "image_count": len(page.get_images()),
                        },
                    )
                )
            pdf_meta = {k: v for k, v in (doc.metadata or {}).items() if v}
        finally:
            doc.close()

        full_text = "\n\n".join(p.text for p in pages if p.text)
        return ParsedDocument(
            pages=pages,
            full_text=full_text,
            page_count=len(pages),
            metadata={"pdf_metadata": pdf_meta, "filename": filename},
            parser_name=self.parser_name,
        )
