"""Document classification interface."""

from app.documents.classification.classifier import (
    BaselineRuleClassifier,
    ClassificationResult,
    DocumentClassifier,
)

__all__ = ["BaselineRuleClassifier", "ClassificationResult", "DocumentClassifier"]
