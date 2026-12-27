"""Citation builder strictly enforcing chunk traceability (never invents citations)."""

from __future__ import annotations

import re
import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import ValidationError
from app.core.schemas import CitationDTO, RetrievedChunk
from app.infrastructure.database.models import Citation

MAX_EXCERPT_CHARS = 320
_SOURCE_TAG_RE = re.compile(r"\[S(\d+)\]")


def filter_cited_chunks(answer_text: str, retrieved_chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """Keep only retrieved chunks explicitly cited as `[Sn]` in `answer_text`.

    If `answer_text` contains no `[Sn]` markers, returns all retrieved chunks only when
    explicitly appropriate? No — return an empty list so uncited sources are never
    falsely presented as supporting citations.
    """
    indices = {int(m.group(1)) for m in _SOURCE_TAG_RE.finditer(answer_text)}
    if not indices:
        return []
    cited: list[RetrievedChunk] = []
    for idx in sorted(indices):
        if 1 <= idx <= len(retrieved_chunks):
            cited.append(retrieved_chunks[idx - 1])
    return cited


def build_citations(
    chunks: list[RetrievedChunk],
    *,
    allowed_chunk_ids: set[uuid.UUID] | None = None,
) -> list[CitationDTO]:
    """Construct structured citations exclusively from retrieved chunks."""
    citations: list[CitationDTO] = []
    for chunk in chunks:
        if allowed_chunk_ids is not None and chunk.chunk_id not in allowed_chunk_ids:
            raise ValidationError(f"Refusing to cite unretrieved chunk_id={chunk.chunk_id}")
        excerpt = chunk.content.strip()
        if len(excerpt) > MAX_EXCERPT_CHARS:
            excerpt = excerpt[: MAX_EXCERPT_CHARS - 3].rstrip() + "..."
        citations.append(
            CitationDTO(
                source_id=chunk.source_id,
                source_title=chunk.source_title,
                source_url=chunk.source_url,
                page_number=chunk.page_number,
                section=chunk.section,
                version=chunk.version,
                chunk_id=chunk.chunk_id,
                excerpt=excerpt,
                score=chunk.rrf_score if chunk.rrf_score is not None else chunk.vector_score,
            )
        )
    return citations


def persist_citations(
    session: Session,
    citations: list[CitationDTO],
    *,
    organization_id: uuid.UUID,
    message_id: uuid.UUID | None = None,
    case_id: uuid.UUID | None = None,
) -> list[CitationDTO]:
    """Persist verified citations tied to a message and/or case."""
    saved: list[CitationDTO] = []
    for cit in citations:
        row = Citation(
            organization_id=organization_id,
            message_id=message_id,
            case_id=case_id,
            source_id=cit.source_id,
            chunk_id=cit.chunk_id,
            source_title=cit.source_title,
            source_url=cit.source_url,
            page_number=cit.page_number,
            section=cit.section,
            version=cit.version,
            excerpt=cit.excerpt,
            score=cit.score,
        )
        session.add(row)
        session.flush()
        saved.append(cit.model_copy(update={"citation_id": row.id}))
    return saved
