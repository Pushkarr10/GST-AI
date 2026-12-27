"""Heading-aware, page-preserving overlapping text chunker."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.core.schemas import PageText

_HEADING_RE = re.compile(r"^(?:#{1,6}\s+(.+)|((?:Section|Clause|Rule|Article)\s+[\dA-Za-z.-]+.*))$")


@dataclass(frozen=True, slots=True)
class ChunkDraft:
    chunk_index: int
    content: str
    page_number: int | None
    section: str | None
    char_start: int
    char_end: int
    metadata: dict[str, Any] = field(default_factory=dict)


class TextChunker:
    """Splits text/pages into overlapping chunks while preserving page and section metadata."""

    def __init__(self, *, chunk_size: int = 800, chunk_overlap: int = 120) -> None:
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be >= 0 and < chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_text(
        self,
        text: str,
        *,
        page_number: int | None = None,
        initial_section: str | None = None,
        start_index: int = 0,
    ) -> tuple[list[ChunkDraft], str | None]:
        cleaned = text.strip()
        if not cleaned:
            return [], initial_section

        paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
        chunks: list[ChunkDraft] = []
        current_section = initial_section
        buffer = ""
        buffer_start = 0
        cursor = 0
        chunk_idx = start_index

        def _flush(buf: str, start_off: int, end_off: int, section: str | None) -> None:
            nonlocal chunk_idx
            text_out = buf.strip()
            if not text_out:
                return
            chunks.append(
                ChunkDraft(
                    chunk_index=chunk_idx,
                    content=text_out,
                    page_number=page_number,
                    section=section,
                    char_start=start_off,
                    char_end=end_off,
                    metadata={"char_count": len(text_out), "word_count": len(text_out.split())},
                )
            )
            chunk_idx += 1

        for para in paragraphs:
            first_line = para.splitlines()[0].strip()
            heading_match = _HEADING_RE.match(first_line)
            if heading_match:
                detected = (heading_match.group(1) or heading_match.group(2) or "").strip()
                if detected and buffer:
                    _flush(buffer, buffer_start, cursor, current_section)
                    buffer = ""
                if detected:
                    current_section = detected[:255]

            # If a single paragraph is longer than chunk_size, slice with overlap
            if len(para) > self.chunk_size:
                if buffer:
                    _flush(buffer, buffer_start, cursor, current_section)
                    buffer = ""
                step = self.chunk_size - self.chunk_overlap
                for offset in range(0, len(para), step):
                    slice_text = para[offset : offset + self.chunk_size]
                    _flush(
                        slice_text,
                        cursor + offset,
                        cursor + offset + len(slice_text),
                        current_section,
                    )
                    if offset + self.chunk_size >= len(para):
                        break
                cursor += len(para) + 2
                buffer_start = cursor
                continue

            candidate = f"{buffer}\n\n{para}" if buffer else para
            if len(candidate) <= self.chunk_size:
                if not buffer:
                    buffer_start = cursor
                buffer = candidate
            else:
                _flush(buffer, buffer_start, cursor, current_section)
                if self.chunk_overlap > 0:
                    tail = buffer[-self.chunk_overlap :].lstrip()
                    buffer = f"{tail}\n\n{para}" if tail else para
                    buffer_start = max(0, cursor - len(tail))
                else:
                    buffer = para
                    buffer_start = cursor
            cursor += len(para) + 2

        if buffer:
            _flush(buffer, buffer_start, cursor, current_section)

        return chunks, current_section

    def chunk_pages(self, pages: list[PageText]) -> list[ChunkDraft]:
        all_chunks: list[ChunkDraft] = []
        section: str | None = None
        next_idx = 0
        for page in pages:
            page_chunks, section = self.chunk_text(
                page.text,
                page_number=page.page_number,
                initial_section=section,
                start_index=next_idx,
            )
            all_chunks.extend(page_chunks)
            next_idx += len(page_chunks)
        return all_chunks


_LEGAL_UNIT_RE = re.compile(
    r"^(?:"
    r"(?P<parent>(?:Section|Rule|Notification|Circular|Instruction|Article)\s+[\dA-Za-z.\-/()]+.*)|"
    r"(?P<sub_rule>\(\d+[A-Za-z]*\)\s+.*)|"
    r"(?P<clause>\([a-z]+\)\s+.*)|"
    r"(?P<proviso>(?:Provided\s+that|Provided\s+further\s+that|Explanation\s*[\d.\-]*)\b.*)|"
    r"(?P<faq>Q\.?\s*\d*[:.\-]\s+.*)"
    r")$",
    re.IGNORECASE,
)


class LegalUnitChunker(TextChunker):
    """Legal-unit-aware chunker preserving parent/child references across splits.

    Recognizes Rules, Sections, Sub-rules `(1)`, Clauses `(a)`, Provisos, Explanations,
    Circular/Notification headings, and individual FAQ entries.
    """

    def chunk_text(
        self,
        text: str,
        *,
        page_number: int | None = None,
        initial_section: str | None = None,
        start_index: int = 0,
    ) -> tuple[list[ChunkDraft], str | None]:
        cleaned = text.strip()
        if not cleaned:
            return [], initial_section

        paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
        chunks: list[ChunkDraft] = []
        parent_ref = initial_section
        current_unit_type = "section"
        current_label = initial_section
        chunk_idx = start_index
        cursor = 0

        def _emit(content: str, start_off: int, end_off: int, label: str | None, unit_type: str, part: int | None = None) -> None:
            nonlocal chunk_idx
            out = content.strip()
            if not out:
                return
            meta: dict[str, Any] = {
                "char_count": len(out),
                "word_count": len(out.split()),
                "unit_type": unit_type,
                "parent_reference": parent_ref,
            }
            if part is not None:
                meta["part_index"] = part
            chunks.append(
                ChunkDraft(
                    chunk_index=chunk_idx,
                    content=out,
                    page_number=page_number,
                    section=(label or parent_ref or "")[:255] or None,
                    char_start=start_off,
                    char_end=end_off,
                    metadata=meta,
                )
            )
            chunk_idx += 1

        for para in paragraphs:
            first_line = para.splitlines()[0].strip()
            match = _LEGAL_UNIT_RE.match(first_line)
            if match:
                if match.group("parent"):
                    parent_ref = match.group("parent").strip()[:200]
                    current_label = parent_ref
                    current_unit_type = "rule_or_section"
                elif match.group("sub_rule"):
                    tag = match.group("sub_rule").split()[0]
                    current_label = f"{parent_ref} {tag}" if parent_ref else tag
                    current_unit_type = "sub_rule"
                elif match.group("clause"):
                    tag = match.group("clause").split()[0]
                    current_label = f"{parent_ref} {tag}" if parent_ref else tag
                    current_unit_type = "clause"
                elif match.group("proviso"):
                    current_label = f"{parent_ref} [Proviso/Explanation]" if parent_ref else "Proviso"
                    current_unit_type = "proviso_or_explanation"
                elif match.group("faq"):
                    q_head = match.group("faq").split("?")[0][:120]
                    current_label = f"FAQ: {q_head}"
                    current_unit_type = "faq_item"

            if len(para) <= self.chunk_size:
                _emit(para, cursor, cursor + len(para), current_label, current_unit_type)
            else:
                step = self.chunk_size - self.chunk_overlap
                part_no = 1
                for offset in range(0, len(para), step):
                    sl = para[offset : offset + self.chunk_size]
                    _emit(sl, cursor + offset, cursor + offset + len(sl), current_label, current_unit_type, part=part_no)
                    part_no += 1
                    if offset + self.chunk_size >= len(para):
                        break
            cursor += len(para) + 2

        return chunks, parent_ref
