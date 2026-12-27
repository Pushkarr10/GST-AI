"""Knowledge-source ingestion pipeline (register -> chunk -> embed -> index)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationError
from app.core.interfaces import ChunkIndexRecord, EmbeddingProvider
from app.core.schemas import PageText
from app.infrastructure.database.models import Document, KnowledgeChunk, KnowledgeSource
from app.infrastructure.database.vector_store import SQLAlchemyVectorStore
from app.infrastructure.storage import compute_sha256
from app.rag.chunking import TextChunker


class KnowledgeIngestionPipeline:
    def __init__(self, *, chunker: TextChunker | None = None) -> None:
        self._chunker = chunker or TextChunker()

    def ingest_text(
        self,
        session: Session,
        embedding_provider: EmbeddingProvider,
        *,
        domain: str,
        title: str,
        content: str | None = None,
        pages: list[PageText] | None = None,
        organization_id: uuid.UUID | None = None,
        source_url: str | None = None,
        jurisdiction: str | None = None,
        source_authority: str | None = None,
        document_type: str | None = None,
        version: str = "1.0",
        effective_from: date | None = None,
        effective_to: date | None = None,
        source_document_id: uuid.UUID | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> tuple[KnowledgeSource, int]:
        if pages:
            chunks = self._chunker.chunk_pages(pages)
            combined_text = "\n\n".join(p.text for p in pages if p.text)
        elif content and content.strip():
            chunks, _ = self._chunker.chunk_text(content, page_number=1)
            combined_text = content.strip()
        else:
            raise ValidationError("Either non-empty `content` or `pages` must be provided")

        if not chunks:
            raise ValidationError("No indexable text chunks could be created from source")

        checksum = compute_sha256(combined_text.encode("utf-8"))
        store = SQLAlchemyVectorStore(session)

        # Idempotency check: avoid duplicating unchanged active source+version
        if source_document_id is not None:
            existing_query = select(KnowledgeSource).where(
                KnowledgeSource.organization_id == organization_id,
                KnowledgeSource.domain == domain,
                KnowledgeSource.source_document_id == source_document_id,
                KnowledgeSource.version == version,
                KnowledgeSource.is_active.is_(True),
            )
        else:
            existing_query = select(KnowledgeSource).where(
                KnowledgeSource.organization_id == organization_id,
                KnowledgeSource.domain == domain,
                KnowledgeSource.title == title,
                KnowledgeSource.version == version,
                KnowledgeSource.checksum_sha256 == checksum,
                KnowledgeSource.is_active.is_(True),
            )
        existing_source = session.execute(existing_query).scalar_one_or_none()

        if existing_source is not None and existing_source.checksum_sha256 == checksum:
            active_count = session.execute(
                select(func.count(KnowledgeChunk.id)).where(
                    KnowledgeChunk.source_id == existing_source.id,
                    KnowledgeChunk.is_active.is_(True),
                    KnowledgeChunk.embedding_model == embedding_provider.model_name,
                    KnowledgeChunk.embedding_model_version == embedding_provider.model_version,
                    KnowledgeChunk.embedding_dimension == embedding_provider.dimension,
                )
            ).scalar_one()
            if active_count > 0:
                return existing_source, int(active_count)

        emb_res = embedding_provider.embed_texts([c.content for c in chunks])
        with session.begin_nested():
            if existing_source is not None:
                # Same source_document_id + version, content changed: preserve prior chunks
                source = existing_source
                source.checksum_sha256 = checksum
                source.title = title
                if source_url is not None:
                    source.source_url = source_url
                if jurisdiction is not None:
                    source.jurisdiction = jurisdiction
                if source_authority is not None:
                    source.source_authority = source_authority
                if document_type is not None:
                    source.document_type = document_type
                if effective_from is not None:
                    source.effective_from = effective_from
                if effective_to is not None:
                    source.effective_to = effective_to
                if metadata:
                    source.metadata_json = {**(source.metadata_json or {}), **metadata}
                session.flush()
            else:
                source = KnowledgeSource(
                    organization_id=organization_id,
                    domain=domain,
                    title=title,
                    source_url=source_url,
                    jurisdiction=jurisdiction,
                    source_authority=source_authority,
                    document_type=document_type,
                    version=version,
                    effective_from=effective_from,
                    effective_to=effective_to,
                    checksum_sha256=checksum,
                    source_document_id=source_document_id,
                    is_active=True,
                    metadata_json=metadata or {},
                )
                session.add(source)
                session.flush()

            records = [
                ChunkIndexRecord(
                    chunk_id=uuid.uuid4(),
                    source_id=source.id,
                    chunk_index=c.chunk_index,
                    content=c.content,
                    embedding=emb_res.vectors[i],
                    page_number=c.page_number,
                    section=c.section,
                    metadata={
                        **c.metadata,
                        "embedding_is_mock": embedding_provider.is_mock,
                    },
                )
                for i, c in enumerate(chunks)
            ]

            indexed = store.upsert_knowledge_chunks(
                source_id=source.id,
                records=records,
                model_name=emb_res.model_name,
                model_version=emb_res.model_version,
                dimension=emb_res.dimension,
                provider_name=embedding_provider.provider_name,
            )
        return source, indexed

    def ingest_from_document(
        self,
        session: Session,
        embedding_provider: EmbeddingProvider,
        *,
        document_id: uuid.UUID,
        organization_id: uuid.UUID,
        title: str | None = None,
        source_url: str | None = None,
        jurisdiction: str | None = None,
        source_authority: str | None = None,
        version: str = "1.0",
        effective_from: date | None = None,
        effective_to: date | None = None,
    ) -> tuple[KnowledgeSource, int]:
        doc = session.get(Document, document_id)
        if doc is None or doc.organization_id != organization_id:
            raise NotFoundError(f"Document {document_id} not found")
        if not doc.extracted_text:
            raise ValidationError(f"Document {document_id} has no extracted text to index")

        pages: list[PageText] = []
        raw_pages = (doc.page_metadata_json or {}).get("pages") or []
        if len(raw_pages) == 1:
            pages = [PageText(page_number=1, text=doc.extracted_text)]
        else:
            # Split cleanly by document chunks if multi-page; fallback to full text
            if doc.chunks:
                grouped: dict[int, list[str]] = {}
                for ch in sorted(doc.chunks, key=lambda x: x.chunk_index):
                    pnum = ch.page_number or 1
                    grouped.setdefault(pnum, []).append(ch.content)
                pages = [
                    PageText(page_number=pnum, text="\n\n".join(texts))
                    for pnum, texts in sorted(grouped.items())
                ]
            else:
                pages = [PageText(page_number=1, text=doc.extracted_text)]

        return self.ingest_text(
            session,
            embedding_provider,
            domain=doc.domain,
            organization_id=organization_id,
            title=title or doc.original_filename,
            pages=pages,
            source_url=source_url,
            jurisdiction=jurisdiction,
            source_authority=source_authority,
            document_type=doc.document_type,
            version=version,
            effective_from=effective_from,
            effective_to=effective_to,
            source_document_id=doc.id,
            metadata={"source_filename": doc.original_filename, "checksum": doc.checksum_sha256},
        )
