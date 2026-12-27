"""OCR providers: mock and optional local Tesseract adapter."""

from __future__ import annotations

import io
import shutil
import time

from app.core.exceptions import ProviderError, ProviderUnavailableError
from app.core.interfaces import OCRProvider, OCRResult
from app.core.schemas import ProviderHealth, ProviderMetadata


class MockOCRProvider(OCRProvider):
    """Mock OCR provider clearly flagging no real OCR ran."""

    def __init__(self) -> None:
        self.provider_name = "mock"
        self.is_mock = True

    def extract_text(self, image_bytes: bytes, *, language: str = "eng+mar") -> OCRResult:
        start = time.perf_counter()
        if not image_bytes:
            raise ProviderError("Cannot perform OCR on empty image bytes")
        elapsed_ms = (time.perf_counter() - start) * 1000
        return OCRResult(
            text="[MOCK OCR — NO REAL OCR ENGINE EXECUTED]",
            confidence=0.0,
            language=language,
            processing_time_ms=round(elapsed_ms, 2),
            metadata=ProviderMetadata(
                provider=self.provider_name,
                model="mock-ocr-v1",
                is_mock=True,
                extra={"byte_length": len(image_bytes)},
            ),
        )

    def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            name="ocr",
            provider=self.provider_name,
            available=True,
            is_mock=True,
            status="healthy",
            detail="Mock OCR provider active (no Tesseract binary required).",
        )


class TesseractOCRProvider(OCRProvider):
    """Optional local Tesseract OCR adapter supporting English + Marathi (`eng+mar`)."""

    def __init__(
        self, *, tesseract_cmd: str | None = None, default_languages: str = "eng+mar"
    ) -> None:
        self.provider_name = "tesseract"
        self.is_mock = False
        self._tesseract_cmd = tesseract_cmd
        self._default_languages = default_languages

    def _check_available(self) -> tuple[bool, str]:
        try:
            import pytesseract  # noqa: F401
        except ImportError:
            return False, "pytesseract package is not installed (install with '.[ocr]')."
        binary = self._tesseract_cmd or shutil.which("tesseract")
        if not binary:
            return False, "tesseract binary not found on PATH and TESSERACT_CMD not set."
        return True, f"Tesseract available at {binary}"

    def extract_text(self, image_bytes: bytes, *, language: str = "eng+mar") -> OCRResult:
        ok, detail = self._check_available()
        if not ok:
            raise ProviderUnavailableError(detail)

        import pytesseract
        from PIL import Image

        if self._tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = self._tesseract_cmd

        lang = language or self._default_languages
        start = time.perf_counter()
        try:
            image = Image.open(io.BytesIO(image_bytes))
            text = pytesseract.image_to_string(image, lang=lang).strip()
        except Exception as exc:
            raise ProviderError(f"Tesseract OCR failed: {type(exc).__name__}") from exc
        elapsed_ms = (time.perf_counter() - start) * 1000
        return OCRResult(
            text=text,
            confidence=None,
            language=lang,
            processing_time_ms=round(elapsed_ms, 2),
            metadata=ProviderMetadata(
                provider=self.provider_name,
                model="tesseract",
                is_mock=False,
                extra={"languages": lang},
            ),
        )

    def health_check(self) -> ProviderHealth:
        ok, detail = self._check_available()
        return ProviderHealth(
            name="ocr",
            provider=self.provider_name,
            available=ok,
            is_mock=False,
            status="healthy" if ok else "unavailable",
            detail=detail,
            metadata={"languages": self._default_languages},
        )
