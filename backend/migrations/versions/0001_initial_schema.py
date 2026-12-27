"""Initial foundational schema with pgvector and PostgreSQL FTS indexes.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-24
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from app.infrastructure.database.base import GUID, EmbeddingVector, JSONDict, SearchVector
from app.infrastructure.database.models import DEFAULT_EMBEDDING_DIMENSION

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    if is_postgres:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "organizations",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False, unique=True),
        sa.Column("metadata_json", JSONDict(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_organizations_slug", "organizations", ["slug"])

    op.create_table(
        "embedding_metadata",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("index_name", sa.String(120), nullable=False, unique=True),
        sa.Column("model_name", sa.String(255), nullable=False),
        sa.Column("model_version", sa.String(64), nullable=False),
        sa.Column("dimension", sa.Integer(), nullable=False),
        sa.Column("provider_name", sa.String(100), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("reindexed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", JSONDict(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_embedding_metadata_index_name", "embedding_metadata", ["index_name"])

    op.create_table(
        "users",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "organization_id",
            GUID(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("preferred_language", sa.String(16), nullable=False, server_default="en"),
        sa.Column("role", sa.String(50), nullable=False, server_default="member"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("organization_id", "email", name="uq_users_org_email"),
    )
    op.create_index("ix_users_organization_id", "users", ["organization_id"])

    op.create_table(
        "cases",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "organization_id",
            GUID(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by_user_id",
            GUID(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("domain", sa.String(100), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="open"),
        sa.Column("metadata_json", JSONDict(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_cases_organization_id", "cases", ["organization_id"])
    op.create_index("ix_cases_domain", "cases", ["domain"])
    op.create_index("ix_cases_status", "cases", ["status"])
    op.create_index("ix_cases_org_domain_status", "cases", ["organization_id", "domain", "status"])

    op.create_table(
        "conversations",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "organization_id",
            GUID(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("case_id", GUID(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("domain", sa.String(100), nullable=False),
        sa.Column("title", sa.String(255), nullable=True),
        sa.Column("language", sa.String(16), nullable=False, server_default="en"),
        sa.Column("metadata_json", JSONDict(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_conversations_organization_id", "conversations", ["organization_id"])
    op.create_index("ix_conversations_case_id", "conversations", ["case_id"])
    op.create_index("ix_conversations_domain", "conversations", ["domain"])

    op.create_table(
        "messages",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "conversation_id",
            GUID(),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            GUID(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("language", sa.String(16), nullable=True),
        sa.Column("provider_name", sa.String(100), nullable=True),
        sa.Column("is_mock", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("metadata_json", JSONDict(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"])
    op.create_index("ix_messages_organization_id", "messages", ["organization_id"])

    op.create_table(
        "documents",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "organization_id",
            GUID(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("case_id", GUID(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=True),
        sa.Column("domain", sa.String(100), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("storage_key", sa.String(512), nullable=False, unique=True),
        sa.Column("processed_text_key", sa.String(512), nullable=True),
        sa.Column("mime_type", sa.String(128), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("checksum_sha256", sa.String(64), nullable=False),
        sa.Column("document_type", sa.String(100), nullable=True),
        sa.Column("processing_status", sa.String(32), nullable=False, server_default="uploaded"),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("page_metadata_json", JSONDict(), nullable=False),
        sa.Column("extraction_metadata_json", JSONDict(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_documents_organization_id", "documents", ["organization_id"])
    op.create_index("ix_documents_case_id", "documents", ["case_id"])
    op.create_index("ix_documents_domain", "documents", ["domain"])
    op.create_index("ix_documents_checksum_sha256", "documents", ["checksum_sha256"])
    op.create_index("ix_documents_document_type", "documents", ["document_type"])
    op.create_index("ix_documents_processing_status", "documents", ["processing_status"])

    op.create_table(
        "document_chunks",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "document_id", GUID(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "organization_id",
            GUID(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("section", sa.String(255), nullable=True),
        sa.Column("char_start", sa.Integer(), nullable=True),
        sa.Column("char_end", sa.Integer(), nullable=True),
        sa.Column("embedding", EmbeddingVector(DEFAULT_EMBEDDING_DIMENSION), nullable=True),
        sa.Column("embedding_model", sa.String(255), nullable=True),
        sa.Column("embedding_dimension", sa.Integer(), nullable=True),
        sa.Column("metadata_json", JSONDict(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_document_chunks_doc_idx"),
    )
    op.create_index("ix_document_chunks_document_id", "document_chunks", ["document_id"])
    op.create_index("ix_document_chunks_organization_id", "document_chunks", ["organization_id"])

    op.create_table(
        "knowledge_sources",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "organization_id",
            GUID(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("domain", sa.String(100), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("source_url", sa.String(1024), nullable=True),
        sa.Column("jurisdiction", sa.String(100), nullable=True),
        sa.Column("source_authority", sa.String(255), nullable=True),
        sa.Column("document_type", sa.String(100), nullable=True),
        sa.Column("version", sa.String(64), nullable=False, server_default="1.0"),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("checksum_sha256", sa.String(64), nullable=True),
        sa.Column(
            "source_document_id",
            GUID(),
            sa.ForeignKey("documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("metadata_json", JSONDict(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_knowledge_sources_organization_id", "knowledge_sources", ["organization_id"]
    )
    op.create_index("ix_knowledge_sources_domain", "knowledge_sources", ["domain"])
    op.create_index("ix_knowledge_sources_jurisdiction", "knowledge_sources", ["jurisdiction"])
    op.create_index(
        "ix_knowledge_sources_source_authority", "knowledge_sources", ["source_authority"]
    )
    op.create_index("ix_knowledge_sources_document_type", "knowledge_sources", ["document_type"])
    op.create_index(
        "ix_knowledge_sources_checksum_sha256", "knowledge_sources", ["checksum_sha256"]
    )
    op.create_index(
        "ix_ks_domain_jurisdiction_active",
        "knowledge_sources",
        ["domain", "jurisdiction", "is_active"],
    )

    op.create_table(
        "knowledge_chunks",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "source_id",
            GUID(),
            sa.ForeignKey("knowledge_sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            GUID(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("domain", sa.String(100), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("section", sa.String(255), nullable=True),
        sa.Column("embedding", EmbeddingVector(DEFAULT_EMBEDDING_DIMENSION), nullable=False),
        sa.Column("embedding_model", sa.String(255), nullable=False),
        sa.Column("embedding_model_version", sa.String(64), nullable=False),
        sa.Column("embedding_dimension", sa.Integer(), nullable=False),
        sa.Column("content_tsv", SearchVector(), nullable=True),
        sa.Column("metadata_json", JSONDict(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("source_id", "chunk_index", name="uq_knowledge_chunks_src_idx"),
    )
    op.create_index("ix_knowledge_chunks_source_id", "knowledge_chunks", ["source_id"])
    op.create_index("ix_knowledge_chunks_organization_id", "knowledge_chunks", ["organization_id"])
    op.create_index("ix_knowledge_chunks_domain", "knowledge_chunks", ["domain"])
    op.create_index("ix_knowledge_chunks_domain_src", "knowledge_chunks", ["domain", "source_id"])

    if is_postgres:
        op.execute(
            "CREATE INDEX ix_knowledge_chunks_content_tsv "
            "ON knowledge_chunks USING gin (content_tsv)"
        )
        op.execute(
            "CREATE INDEX ix_knowledge_chunks_embedding_hnsw ON knowledge_chunks "
            "USING hnsw (embedding vector_cosine_ops)"
        )

    op.create_table(
        "extracted_facts",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "organization_id",
            GUID(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("case_id", GUID(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("domain", sa.String(100), nullable=False),
        sa.Column("fact_key", sa.String(160), nullable=False),
        sa.Column("raw_value", sa.Text(), nullable=True),
        sa.Column("normalized_value_json", JSONDict(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column(
            "source_document_id",
            GUID(),
            sa.ForeignKey("documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "source_document_chunk_id",
            GUID(),
            sa.ForeignKey("document_chunks.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "source_message_id",
            GUID(),
            sa.ForeignKey("messages.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("evidence_excerpt", sa.Text(), nullable=True),
        sa.Column("conflict_group", sa.String(120), nullable=True),
        sa.Column("extractor_version", sa.String(64), nullable=False, server_default="1.0"),
        sa.Column("metadata_json", JSONDict(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_extracted_facts_organization_id", "extracted_facts", ["organization_id"])
    op.create_index("ix_extracted_facts_case_id", "extracted_facts", ["case_id"])
    op.create_index("ix_extracted_facts_domain", "extracted_facts", ["domain"])
    op.create_index("ix_extracted_facts_fact_key", "extracted_facts", ["fact_key"])
    op.create_index("ix_extracted_facts_status", "extracted_facts", ["status"])
    op.create_index("ix_extracted_facts_conflict_group", "extracted_facts", ["conflict_group"])

    op.create_table(
        "citations",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "organization_id",
            GUID(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "message_id", GUID(), sa.ForeignKey("messages.id", ondelete="CASCADE"), nullable=True
        ),
        sa.Column("case_id", GUID(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=True),
        sa.Column(
            "source_id",
            GUID(),
            sa.ForeignKey("knowledge_sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "chunk_id",
            GUID(),
            sa.ForeignKey("knowledge_chunks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_title", sa.String(512), nullable=False),
        sa.Column("source_url", sa.String(1024), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("section", sa.String(255), nullable=True),
        sa.Column("version", sa.String(64), nullable=True),
        sa.Column("excerpt", sa.Text(), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_citations_organization_id", "citations", ["organization_id"])
    op.create_index("ix_citations_message_id", "citations", ["message_id"])
    op.create_index("ix_citations_case_id", "citations", ["case_id"])
    op.create_index("ix_citations_source_id", "citations", ["source_id"])
    op.create_index("ix_citations_chunk_id", "citations", ["chunk_id"])

    op.create_table(
        "workflow_states",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "organization_id",
            GUID(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "case_id",
            GUID(),
            sa.ForeignKey("cases.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("domain", sa.String(100), nullable=False),
        sa.Column("workflow_id", sa.String(120), nullable=False),
        sa.Column("current_state", sa.String(120), nullable=False),
        sa.Column("previous_state", sa.String(120), nullable=True),
        sa.Column("state_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("history_json", JSONDict(), nullable=False),
        sa.Column("context_json", JSONDict(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_workflow_states_organization_id", "workflow_states", ["organization_id"])
    op.create_index("ix_workflow_states_case_id", "workflow_states", ["case_id"])
    op.create_index("ix_workflow_states_domain", "workflow_states", ["domain"])
    op.create_index("ix_workflow_states_current_state", "workflow_states", ["current_state"])

    op.create_table(
        "generated_artifacts",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "organization_id",
            GUID(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("case_id", GUID(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("domain", sa.String(100), nullable=False),
        sa.Column("artifact_type", sa.String(100), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("storage_key", sa.String(512), nullable=True),
        sa.Column("mime_type", sa.String(128), nullable=True),
        sa.Column("checksum_sha256", sa.String(64), nullable=True),
        sa.Column("content_json", JSONDict(), nullable=False),
        sa.Column("generator_version", sa.String(64), nullable=False, server_default="1.0"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_generated_artifacts_organization_id", "generated_artifacts", ["organization_id"]
    )
    op.create_index("ix_generated_artifacts_case_id", "generated_artifacts", ["case_id"])
    op.create_index("ix_generated_artifacts_domain", "generated_artifacts", ["domain"])

    op.create_table(
        "audit_events",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column(
            "organization_id",
            GUID(),
            sa.ForeignKey("organizations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("case_id", GUID(), sa.ForeignKey("cases.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor", sa.String(160), nullable=False, server_default="system"),
        sa.Column("event_type", sa.String(120), nullable=False),
        sa.Column("entity_type", sa.String(100), nullable=True),
        sa.Column("entity_id", sa.String(64), nullable=True),
        sa.Column("request_id", sa.String(100), nullable=True),
        sa.Column("payload_json", JSONDict(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_audit_events_organization_id", "audit_events", ["organization_id"])
    op.create_index("ix_audit_events_case_id", "audit_events", ["case_id"])
    op.create_index("ix_audit_events_event_type", "audit_events", ["event_type"])
    op.create_index("ix_audit_events_request_id", "audit_events", ["request_id"])


def downgrade() -> None:
    for table in (
        "audit_events",
        "generated_artifacts",
        "workflow_states",
        "citations",
        "extracted_facts",
        "knowledge_chunks",
        "knowledge_sources",
        "document_chunks",
        "documents",
        "messages",
        "conversations",
        "cases",
        "users",
        "embedding_metadata",
        "organizations",
    ):
        op.drop_table(table)
