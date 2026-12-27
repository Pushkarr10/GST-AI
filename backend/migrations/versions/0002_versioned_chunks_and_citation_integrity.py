"""Add versioned knowledge chunks and protect historical citations from cascade delete.

Revision ID: 0002_versioned_chunks_citations
Revises: 0001_initial_schema
Create Date: 2026-12-24
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0002_versioned_chunks_citations"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    with op.batch_alter_table("knowledge_chunks") as batch_op:
        batch_op.add_column(
            sa.Column("chunk_version", sa.Integer(), nullable=False, server_default="1")
        )
        batch_op.add_column(
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true())
        )
        batch_op.add_column(
            sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("content_sha256", sa.String(64), nullable=True))
        batch_op.drop_constraint("uq_knowledge_chunks_src_idx", type_="unique")
        batch_op.create_unique_constraint(
            "uq_knowledge_chunks_src_ver_idx",
            ["source_id", "chunk_version", "chunk_index"],
        )
        batch_op.create_index("ix_knowledge_chunks_is_active", ["is_active"])
        batch_op.create_index("ix_knowledge_chunks_content_sha256", ["content_sha256"])
        batch_op.create_index(
            "ix_knowledge_chunks_source_active", ["source_id", "is_active"]
        )

    if is_postgres:
        # Update FK delete actions on PostgreSQL (RESTRICT prevents accidental evidence loss)
        op.execute(
            "ALTER TABLE knowledge_chunks DROP CONSTRAINT IF EXISTS knowledge_chunks_source_id_fkey"
        )
        op.execute(
            "ALTER TABLE knowledge_chunks ADD CONSTRAINT knowledge_chunks_source_id_fkey "
            "FOREIGN KEY (source_id) REFERENCES knowledge_sources(id) ON DELETE RESTRICT"
        )
        op.execute("ALTER TABLE citations DROP CONSTRAINT IF EXISTS citations_source_id_fkey")
        op.execute(
            "ALTER TABLE citations ADD CONSTRAINT citations_source_id_fkey "
            "FOREIGN KEY (source_id) REFERENCES knowledge_sources(id) ON DELETE RESTRICT"
        )
        op.execute("ALTER TABLE citations DROP CONSTRAINT IF EXISTS citations_chunk_id_fkey")
        op.execute(
            "ALTER TABLE citations ADD CONSTRAINT citations_chunk_id_fkey "
            "FOREIGN KEY (chunk_id) REFERENCES knowledge_chunks(id) ON DELETE RESTRICT"
        )


def downgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    if is_postgres:
        op.execute("ALTER TABLE citations DROP CONSTRAINT IF EXISTS citations_chunk_id_fkey")
        op.execute(
            "ALTER TABLE citations ADD CONSTRAINT citations_chunk_id_fkey "
            "FOREIGN KEY (chunk_id) REFERENCES knowledge_chunks(id) ON DELETE CASCADE"
        )
        op.execute("ALTER TABLE citations DROP CONSTRAINT IF EXISTS citations_source_id_fkey")
        op.execute(
            "ALTER TABLE citations ADD CONSTRAINT citations_source_id_fkey "
            "FOREIGN KEY (source_id) REFERENCES knowledge_sources(id) ON DELETE CASCADE"
        )
        op.execute(
            "ALTER TABLE knowledge_chunks DROP CONSTRAINT IF EXISTS knowledge_chunks_source_id_fkey"
        )
        op.execute(
            "ALTER TABLE knowledge_chunks ADD CONSTRAINT knowledge_chunks_source_id_fkey "
            "FOREIGN KEY (source_id) REFERENCES knowledge_sources(id) ON DELETE CASCADE"
        )

    with op.batch_alter_table("knowledge_chunks") as batch_op:
        batch_op.drop_index("ix_knowledge_chunks_source_active")
        batch_op.drop_index("ix_knowledge_chunks_content_sha256")
        batch_op.drop_index("ix_knowledge_chunks_is_active")
        batch_op.drop_constraint("uq_knowledge_chunks_src_ver_idx", type_="unique")
        batch_op.create_unique_constraint(
            "uq_knowledge_chunks_src_idx", ["source_id", "chunk_index"]
        )
        batch_op.drop_column("content_sha256")
        batch_op.drop_column("superseded_at")
        batch_op.drop_column("is_active")
        batch_op.drop_column("chunk_version")
