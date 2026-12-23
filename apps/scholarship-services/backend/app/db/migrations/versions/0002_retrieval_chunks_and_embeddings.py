"""Add retrieval chunk metadata and 768-dim pgvector scholarship_embeddings (Phase C5).

Forward-only migration preserving migration `0001_initial_scholarships_schema`
and all existing scholarship records.

- Extends `scholarship_chunks` with `chunk_key` (backfilled safely if pre-existing
  rows are ever encountered before applying NOT NULL + UNIQUE), `document_code`,
  `section_heading`, and `chunk_index`.
- Creates `scholarship_embeddings` with strict `vector(768)` column, model/version
  isolation constraint, and HNSW `vector_cosine_ops` index.

Revision ID: 0002_retrieval_embeddings
Revises: 0001_initial_scholarships_schema
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0002_retrieval_embeddings"
down_revision: str | None = "0001_initial_scholarships_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EMBEDDING_DIMENSION = 768


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # 1. Additive columns on `scholarship_chunks`
    op.add_column("scholarship_chunks", sa.Column("chunk_key", sa.Text(), nullable=True))
    op.add_column("scholarship_chunks", sa.Column("document_code", sa.Text(), nullable=True))
    op.add_column("scholarship_chunks", sa.Column("section_heading", sa.Text(), nullable=True))
    op.add_column(
        "scholarship_chunks",
        sa.Column(
            "chunk_index",
            sa.SmallInteger(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )

    # Safe backfill if any pre-existing chunk rows are encountered before NOT NULL.
    op.execute(
        """
        UPDATE scholarship_chunks
        SET chunk_key = 'legacy:' || id::text
        WHERE chunk_key IS NULL
        """
    )

    op.alter_column("scholarship_chunks", "chunk_key", nullable=False)
    op.create_unique_constraint(
        "uq_scholarship_chunks_chunk_key",
        "scholarship_chunks",
        ["chunk_key"],
    )
    op.create_check_constraint(
        "ck_scholarship_chunks_chunk_index_non_negative",
        "scholarship_chunks",
        "chunk_index >= 0",
    )
    op.create_index(
        "ix_scholarship_chunks_scheme_document_code",
        "scholarship_chunks",
        ["scheme_id", "document_code"],
        postgresql_where=sa.text("document_code IS NOT NULL"),
    )

    # 2. Model- and version-isolated 768-dim pgvector embeddings table
    op.create_table(
        "scholarship_embeddings",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("chunk_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("embedding_model", sa.Text(), nullable=False),
        sa.Column("embedding_version", sa.Text(), nullable=False),
        sa.Column("embedding_dim", sa.Integer(), nullable=False),
        sa.Column("embedding", Vector(EMBEDDING_DIMENSION), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            f"embedding_dim = {EMBEDDING_DIMENSION}",
            name="ck_scholarship_embeddings_embedding_dim_768",
        ),
        sa.ForeignKeyConstraint(
            ["chunk_id"],
            ["scholarship_chunks.id"],
            name="fk_scholarship_embeddings_chunk_id_scholarship_chunks",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_scholarship_embeddings"),
        sa.UniqueConstraint(
            "chunk_id",
            "embedding_model",
            "embedding_version",
            name="uq_scholarship_embeddings_chunk_model_version",
        ),
    )
    op.create_index(
        "ix_scholarship_embeddings_embedding_hnsw",
        "scholarship_embeddings",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.create_index(
        "ix_scholarship_embeddings_model_version",
        "scholarship_embeddings",
        ["embedding_model", "embedding_version"],
    )


def downgrade() -> None:
    op.drop_index("ix_scholarship_embeddings_model_version", table_name="scholarship_embeddings")
    op.drop_index("ix_scholarship_embeddings_embedding_hnsw", table_name="scholarship_embeddings")
    op.drop_table("scholarship_embeddings")

    op.drop_index("ix_scholarship_chunks_scheme_document_code", table_name="scholarship_chunks")
    op.drop_constraint(
        "ck_scholarship_chunks_chunk_index_non_negative",
        "scholarship_chunks",
        type_="check",
    )
    op.drop_constraint(
        "uq_scholarship_chunks_chunk_key",
        "scholarship_chunks",
        type_="unique",
    )
    op.drop_column("scholarship_chunks", "chunk_index")
    op.drop_column("scholarship_chunks", "section_heading")
    op.drop_column("scholarship_chunks", "document_code")
    op.drop_column("scholarship_chunks", "chunk_key")
