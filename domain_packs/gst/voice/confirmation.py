"""Critical identifier extraction and read-back confirmation for voice transcripts.

Supports English, Marathi, and Marathi-English code-switched transcripts.
Safety rules:
- NEVER silently accept an unconfirmed critical identifier (GSTIN, PIN, plot/Gat, date).
- Detect self-corrections (e.g. "sorry", "nahi", "नाही") and flag ambiguity explicitly.
- Preserve the verbatim transcript untouched.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field

_GSTIN_RE = re.compile(r"\b\d{2}[A-Z0-9]{13}\b", re.IGNORECASE)
_PIN_RE = re.compile(r"\b\d{6}\b")
_PLOT_RE = re.compile(
    r"(?:plot|gala|unit|प्लॉट|गाळा)\s*(?:no\.?|number|क्रमांक)?\s*([A-Za-z0-9/\-]+)",
    re.IGNORECASE,
)
_GAT_RE = re.compile(
    r"(?:gat|survey|s\.?no\.?|गट|सर्व्हे)\s*(?:no\.?|number|क्रमांक)?\s*([A-Za-z0-9/\-]+)",
    re.IGNORECASE,
)
_DATE_RE = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b")
_SELF_CORRECTION_MARKERS = (
    "sorry",
    "correction",
    "actually",
    "i mean",
    "no wait",
    "nahi",
    "naahi",
    "नाही",
    "चूक",
    "दुरुस्ती",
    "म्हणजे",
)


class CriticalIdentifierCandidates(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_transcript: str
    gstins: list[str] = Field(default_factory=list)
    pin_codes: list[str] = Field(default_factory=list)
    plot_numbers: list[str] = Field(default_factory=list)
    gat_survey_numbers: list[str] = Field(default_factory=list)
    dates: list[str] = Field(default_factory=list)
    self_correction_detected: bool = False
    has_ambiguity: bool = False
    confirmation_required: bool = True
    readback_prompt_en: str = ""
    readback_prompt_mr: str = ""


def extract_critical_identifiers(transcript: str) -> CriticalIdentifierCandidates:
    """Extract critical GST identifiers from a raw transcript and require read-back."""
    lower = transcript.lower()
    gstins = list(dict.fromkeys(m.group(0).upper() for m in _GSTIN_RE.finditer(transcript)))
    # Exclude 6-digit substrings inside 15-char GSTINs
    gstin_spans = [m.span() for m in _GSTIN_RE.finditer(transcript)]
    pins = [
        m.group(0)
        for m in _PIN_RE.finditer(transcript)
        if not any(s <= m.start() and m.end() <= e for s, e in gstin_spans)
    ]
    pins = list(dict.fromkeys(pins))
    plots = list(dict.fromkeys(m.group(1) for m in _PLOT_RE.finditer(transcript)))
    gats = list(dict.fromkeys(m.group(1) for m in _GAT_RE.finditer(transcript)))
    dates = list(dict.fromkeys(m.group(0) for m in _DATE_RE.finditer(transcript)))

    self_corrected = any(marker in lower for marker in _SELF_CORRECTION_MARKERS)
    ambiguous = self_corrected or any(
        len(lst) > 1 for lst in (gstins, pins, plots, gats, dates)
    )

    parts_en: list[str] = []
    parts_mr: list[str] = []
    if gstins:
        parts_en.append(f"GSTIN {gstins[-1]}")
        parts_mr.append(f"GSTIN {gstins[-1]}")
    if plots:
        parts_en.append(f"plot/unit number {plots[-1]}")
        parts_mr.append(f"प्लॉट/युनिट क्रमांक {plots[-1]}")
    if gats:
        parts_en.append(f"Gat/Survey number {gats[-1]}")
        parts_mr.append(f"गट/सर्व्हे क्रमांक {gats[-1]}")
    if pins:
        parts_en.append(f"PIN {pins[-1]}")
        parts_mr.append(f"पिन कोड {pins[-1]}")
    if dates:
        parts_en.append(f"date {dates[-1]}")
        parts_mr.append(f"तारीख {dates[-1]}")

    if parts_en:
        joined_en = ", ".join(parts_en)
        joined_mr = ", ".join(parts_mr)
        warn_en = " (I noticed a correction or multiple values.)" if ambiguous else ""
        warn_mr = " (मला दुरुस्ती किंवा एकापेक्षा जास्त आकडे ऐकू आले.)" if ambiguous else ""
        readback_en = f"I heard {joined_en}.{warn_en} Is that correct?"
        readback_mr = f"मला {joined_mr} ऐकू आले.{warn_mr} हे बरोबर आहे का?"
    else:
        readback_en = "I could not capture any critical identifiers. Please type or repeat them."
        readback_mr = "कोणतीही महत्त्वाची माहिती स्पष्ट ऐकू आली नाही. कृपया पुन्हा सांगा किंवा टाइप करा."

    return CriticalIdentifierCandidates(
        raw_transcript=transcript,
        gstins=gstins,
        pin_codes=pins,
        plot_numbers=plots,
        gat_survey_numbers=gats,
        dates=dates,
        self_correction_detected=self_corrected,
        has_ambiguity=ambiguous,
        confirmation_required=True,
        readback_prompt_en=readback_en,
        readback_prompt_mr=readback_mr,
    )
