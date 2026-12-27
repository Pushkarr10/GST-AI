"""DOCX parser using python-docx."""

from __future__ import annotations

import io

from docx import Document as DocxDocument

from app.core.exceptions import DocumentProcessingError
from app.core.interfaces import DocumentParser
from app.core.schemas import PageText, ParsedDocument


class DOCXDocumentParser(DocumentParser):
    parser_name = "python-docx"
    supported_extensions = frozenset({".docx"})
    supported_mime_types = frozenset(
        {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
    )

    def parse(self, content: bytes, *, filename: str) -> ParsedDocument:
        try:
            doc = DocxDocument(io.BytesIO(content))
        except Exception as exc:
            raise DocumentProcessingError(
                f"Failed to parse DOCX '{filename}': {type(exc).__name__}"
            ) from exc

        blocks: list[str] = []
        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue
            style_name = (para.style.name if para.style else "") or ""
            if style_name.lower().startswith("heading"):
                blocks.append(f"# {text}")
            else:
                blocks.append(text)

        for table in doc.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    blocks.append(" | ".join(cells))

        full_text = "\n\n".join(blocks)
        props = doc.core_properties
        doc_meta = {
            k: v
            for k, v in {
                "title": props.title,
                "author": props.author,
                "subject": props.subject,
            }.items()
            if v
        }
        return ParsedDocument(
            pages=[PageText(page_number=1, text=full_text, needs_ocr=False)],
            full_text=full_text,
            page_count=1,
            metadata={"docx_metadata": doc_meta, "filename": filename},
            parser_name=self.parser_name,
        )
