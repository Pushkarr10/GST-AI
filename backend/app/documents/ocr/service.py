"""OCR service coordinating scanned PDF pages and image documents."""

from __future__ import annotations

import pymupdf

from app.core.interfaces import OCRProvider, OCRResult
from app.core.schemas import PageText


class OCRService:
    def __init__(self, provider: OCRProvider, *, default_language: str = "eng+mar") -> None:
        self._provider = provider
        self._default_language = default_language

    def extract_from_image(self, image_bytes: bytes, *, language: str | None = None) -> OCRResult:
        return self._provider.extract_text(image_bytes, language=language or self._default_language)

    def apply_ocr_to_pdf_pages(
        self,
        pdf_bytes: bytes,
        pages: list[PageText],
        *,
        language: str | None = None,
    ) -> tuple[list[PageText], list[dict[str, object]]]:
        """Run OCR only on pages flagged `needs_ocr=True`."""
        flagged = [p for p in pages if p.needs_ocr]
        if not flagged:
            return pages, []

        ocr_logs: list[dict[str, object]] = []
        updated: list[PageText] = []
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        try:
            for page_obj in pages:
                if not page_obj.needs_ocr:
                    updated.append(page_obj)
                    continue
                pdf_page = doc.load_page(page_obj.page_number - 1)
                pix = pdf_page.get_pixmap(dpi=200)
                img_bytes = pix.tobytes("png")
                result = self.extract_from_image(img_bytes, language=language)
                ocr_text = result.text.strip()
                combined = f"{page_obj.text}\n{ocr_text}".strip() if page_obj.text else ocr_text
                updated.append(
                    page_obj.model_copy(
                        update={
                            "text": combined,
                            "ocr_applied": True,
                            "ocr_confidence": result.confidence,
                            "metadata": {
                                **page_obj.metadata,
                                "ocr_provider": result.metadata.provider,
                                "ocr_is_mock": result.metadata.is_mock,
                            },
                        }
                    )
                )
                ocr_logs.append(
                    {
                        "page_number": page_obj.page_number,
                        "provider": result.metadata.provider,
                        "is_mock": result.metadata.is_mock,
                        "processing_time_ms": result.processing_time_ms,
                    }
                )
        finally:
            doc.close()
        return updated, ocr_logs
