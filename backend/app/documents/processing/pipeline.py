"""End-to-end reusable document processing pipeline.

Pipeline stages:
1. Validate upload (filename, extension, MIME, size)
2. Store original immutable file in `uploads/`
3. Compute SHA-256 checksum
4. Detect file type & select parser (PDF / DOCX / TXT / Image OCR)
5. Run OCR fallback on scanned PDF pages or image files
6. Clean extracted text and persist derived text separately in `processed/`
7. Classify document via DocumentClassifier interface
8. Record status, page info, extraction metadata, and errors on `Document`
9. Chunk document and optionally generate & persist DocumentChunk embeddings
"""

from __future__ import annotations

import mimetypes
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import Settings
from app.core.exceptions import DocumentProcessingError, NotFoundError
from app.core.interfaces import EmbeddingProvider, FileStorageProvider
from app.core.schemas import DocumentStatus, PageText, ParsedDocument
from app.core.security import validate_upload_metadata
from app.documents.classification import BaselineRuleClassifier, DocumentClassifier
from app.documents.ocr import OCRService
from app.documents.parsers import ParserRegistry
from app.documents.processing.cleaner import clean_extracted_text
from app.infrastructure.database.models import Document, DocumentChunk
from app.infrastructure.storage import compute_sha256
from app.rag.chunking import TextChunker

IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".tiff"})


class DocumentProcessingPipeline:
    def __init__(
        self,
        *,
        settings: Settings,
        storage: FileStorageProvider,
        ocr_service: OCRService,
        parser_registry: ParserRegistry | None = None,
        classifier: DocumentClassifier | None = None,
        chunker: TextChunker | None = None,
    ) -> None:
        self._settings = settings
        self._storage = storage
        self._ocr_service = ocr_service
        self._parsers = parser_registry or ParserRegistry()
        self._classifier = classifier or BaselineRuleClassifier()
        self._chunker = chunker or TextChunker(
            chunk_size=settings.rag_chunk_size,
            chunk_overlap=settings.rag_chunk_overlap,
        )

    def ingest_upload(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        domain: str,
        filename: str,
        content: bytes,
        content_type: str | None = None,
        case_id: uuid.UUID | None = None,
        document_type_override: str | None = None,
        embedding_provider: EmbeddingProvider | None = None,
        create_chunks: bool = True,
    ) -> Document:
        safe_name = validate_upload_metadata(
            filename=filename,
            content_type=content_type,
            size_bytes=len(content),
            max_size_bytes=self._settings.max_upload_size_bytes,
            allowed_extensions=self._settings.allowed_upload_extensions,
        )
        detected_mime = (
            content_type.split(";", 1)[0].strip().lower()
            if content_type
            else (mimetypes.guess_type(safe_name)[0] or "application/octet-stream")
        )
        checksum = compute_sha256(content)
        doc_id = uuid.uuid4()
        relative_key = f"{organization_id}/{doc_id}_{safe_name}"
        storage_key = self._storage.save("uploads", relative_key, content)

        document = Document(
            id=doc_id,
            organization_id=organization_id,
            case_id=case_id,
            domain=domain,
            original_filename=safe_name,
            storage_key=storage_key,
            mime_type=detected_mime,
            file_size_bytes=len(content),
            checksum_sha256=checksum,
            processing_status=DocumentStatus.PROCESSING,
            page_metadata_json={},
            extraction_metadata_json={},
        )
        session.add(document)
        session.flush()

        try:
            parsed, ocr_logs = self._extract(content, safe_name, detected_mime)
            cleaned_pages = [
                p.model_copy(update={"text": clean_extracted_text(p.text)}) for p in parsed.pages
            ]
            cleaned_full = clean_extracted_text(
                "\n\n".join(p.text for p in cleaned_pages if p.text)
            )
            processed_key = self._storage.save(
                "processed",
                f"{organization_id}/{doc_id}.txt",
                cleaned_full.encode("utf-8"),
            )

            classification = self._classifier.classify(
                filename=safe_name, text=cleaned_full, domain=domain
            )
            document.processed_text_key = processed_key
            document.extracted_text = cleaned_full
            document.page_count = parsed.page_count
            document.document_type = document_type_override or classification.document_type
            document.page_metadata_json = {
                "pages": [
                    {
                        "page_number": p.page_number,
                        "char_count": len(p.text),
                        "needs_ocr": p.needs_ocr,
                        "ocr_applied": p.ocr_applied,
                        "ocr_confidence": p.ocr_confidence,
                    }
                    for p in cleaned_pages
                ]
            }
            document.extraction_metadata_json = {
                "parser": parsed.parser_name,
                "parser_metadata": parsed.metadata,
                "ocr_events": ocr_logs,
                "classifier": classification.classifier_name,
                "classification_confidence": classification.confidence,
            }
            document.processing_status = DocumentStatus.PROCESSED
            document.error_message = None

            if create_chunks and cleaned_full:
                chunks = self._chunker.chunk_pages(cleaned_pages)
                vectors: list[list[float]] | None = None
                emb_model: str | None = None
                emb_dim: int | None = None
                if embedding_provider is not None and chunks:
                    emb_result = embedding_provider.embed_texts([c.content for c in chunks])
                    vectors = emb_result.vectors
                    emb_model = emb_result.model_name
                    emb_dim = emb_result.dimension

                for idx, chunk in enumerate(chunks):
                    session.add(
                        DocumentChunk(
                            document_id=document.id,
                            organization_id=organization_id,
                            chunk_index=chunk.chunk_index,
                            content=chunk.content,
                            page_number=chunk.page_number,
                            section=chunk.section,
                            char_start=chunk.char_start,
                            char_end=chunk.char_end,
                            embedding=vectors[idx] if vectors is not None else None,
                            embedding_model=emb_model,
                            embedding_dimension=emb_dim,
                            metadata_json=chunk.metadata,
                        )
                    )
            session.flush()
            return document
        except Exception as exc:
            document.processing_status = DocumentStatus.FAILED
            document.error_message = f"{type(exc).__name__}: {exc}"
            session.flush()
            if isinstance(exc, DocumentProcessingError):
                raise
            raise DocumentProcessingError(
                f"Document processing failed for '{safe_name}': {type(exc).__name__}"
            ) from exc

    def _extract(
        self, content: bytes, filename: str, mime_type: str
    ) -> tuple[ParsedDocument, list[dict[str, object]]]:
        ext = Path(filename).suffix.lower()
        if ext in IMAGE_EXTENSIONS:
            ocr_result = self._ocr_service.extract_from_image(content)
            page = PageText(
                page_number=1,
                text=ocr_result.text,
                needs_ocr=True,
                ocr_applied=True,
                ocr_confidence=ocr_result.confidence,
                metadata={"ocr_provider": ocr_result.metadata.provider},
            )
            return (
                ParsedDocument(
                    pages=[page],
                    full_text=ocr_result.text,
                    page_count=1,
                    metadata={"filename": filename, "ocr_is_mock": ocr_result.metadata.is_mock},
                    parser_name=f"ocr:{ocr_result.metadata.provider}",
                ),
                [
                    {
                        "page_number": 1,
                        "provider": ocr_result.metadata.provider,
                        "is_mock": ocr_result.metadata.is_mock,
                        "processing_time_ms": ocr_result.processing_time_ms,
                    }
                ],
            )

        parser = self._parsers.get_parser(filename=filename, mime_type=mime_type)
        if parser is None:
            raise DocumentProcessingError(
                f"No parser registered for file '{filename}' ({mime_type})"
            )
        parsed = parser.parse(content, filename=filename)
        ocr_logs: list[dict[str, object]] = []
        if ext == ".pdf" and any(p.needs_ocr for p in parsed.pages):
            updated_pages, ocr_logs = self._ocr_service.apply_ocr_to_pdf_pages(
                content, parsed.pages
            )
            parsed = parsed.model_copy(
                update={
                    "pages": updated_pages,
                    "full_text": "\n\n".join(p.text for p in updated_pages if p.text),
                }
            )
        return parsed, ocr_logs

    def get_document(
        self,
        session: Session,
        document_id: uuid.UUID,
        *,
        organization_id: uuid.UUID | None = None,
    ) -> Document:
        doc = session.get(Document, document_id)
        if doc is None:
            raise NotFoundError(f"Document {document_id} not found")
        if organization_id is not None and doc.organization_id != organization_id:
            raise NotFoundError(f"Document {document_id} not found")
        return doc
