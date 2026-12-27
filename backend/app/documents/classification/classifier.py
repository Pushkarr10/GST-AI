"""Document classification interface and lightweight domain-agnostic baseline."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar, Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class ClassificationResult:
    document_type: str
    confidence: float
    classifier_name: str
    metadata: dict[str, str] = field(default_factory=dict)


@runtime_checkable
class DocumentClassifier(Protocol):
    classifier_name: str

    def classify(self, *, filename: str, text: str, domain: str) -> ClassificationResult: ...


class BaselineRuleClassifier(DocumentClassifier):
    """Minimal filename/extension baseline classifier (no domain-specific rules)."""

    classifier_name = "baseline_extension"

    _EXT_MAP: ClassVar[dict[str, str]] = {
        ".pdf": "pdf_document",
        ".docx": "word_document",
        ".txt": "text_document",
        ".md": "markdown_document",
        ".png": "image_document",
        ".jpg": "image_document",
        ".jpeg": "image_document",
        ".tiff": "image_document",
    }

    def classify(self, *, filename: str, text: str, domain: str) -> ClassificationResult:
        ext = Path(filename).suffix.lower()
        doc_type = self._EXT_MAP.get(ext, "generic_document")
        return ClassificationResult(
            document_type=doc_type,
            confidence=0.5 if ext in self._EXT_MAP else 0.1,
            classifier_name=self.classifier_name,
            metadata={"domain": domain, "extension": ext},
        )
