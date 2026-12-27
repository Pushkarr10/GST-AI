"""Lightweight script-based language detection for English, Marathi, and code-switched text."""

from __future__ import annotations

import re
from dataclasses import dataclass

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_RE = re.compile(r"[A-Za-z]")


@dataclass(frozen=True, slots=True)
class LanguageDetectionResult:
    language: str  # "en" | "mr" | "mr-en" | "unknown"
    confidence: float
    devanagari_ratio: float
    latin_ratio: float
    is_code_switched: bool


def detect_script_language(text: str) -> LanguageDetectionResult:
    """Detect whether text is Latin (en), Devanagari (mr), or code-switched (mr-en).

    Note: Devanagari is shared across Marathi and Hindi; this heuristic is an initial
    routing signal, not a verified language-ID model.
    """
    dev_count = len(_DEVANAGARI_RE.findall(text))
    lat_count = len(_LATIN_RE.findall(text))
    total = dev_count + lat_count
    if total == 0:
        return LanguageDetectionResult(
            language="unknown",
            confidence=0.0,
            devanagari_ratio=0.0,
            latin_ratio=0.0,
            is_code_switched=False,
        )
    dev_ratio = round(dev_count / total, 4)
    lat_ratio = round(lat_count / total, 4)
    if dev_ratio >= 0.15 and lat_ratio >= 0.15:
        return LanguageDetectionResult(
            language="mr-en",
            confidence=0.7,
            devanagari_ratio=dev_ratio,
            latin_ratio=lat_ratio,
            is_code_switched=True,
        )
    if dev_ratio > lat_ratio:
        return LanguageDetectionResult(
            language="mr",
            confidence=round(dev_ratio, 4),
            devanagari_ratio=dev_ratio,
            latin_ratio=lat_ratio,
            is_code_switched=False,
        )
    return LanguageDetectionResult(
        language="en",
        confidence=round(lat_ratio, 4),
        devanagari_ratio=dev_ratio,
        latin_ratio=lat_ratio,
        is_code_switched=False,
    )
