"""initial schema

Revision ID: 4fe3e8141180
Revises:
Create Date: 2026-12-30 16:12:20.174590

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '4fe3e8141180'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.execute(
        """
        CREATE TABLE documents (
            id BIGSERIAL PRIMARY KEY,
            title TEXT NOT NULL,
            version_date DATE NOT NULL,
            source_url TEXT NOT NULL,
            licence TEXT NOT NULL,
            sha256 TEXT NOT NULL UNIQUE,
            ingested_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )

    op.execute(
        """
        CREATE TABLE chunks (
            id BIGSERIAL PRIMARY KEY,
            document_id BIGINT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            pdf_page INTEGER NOT NULL,
            printed_page INTEGER,
            chunk_index INTEGER NOT NULL,
            section_path TEXT,
            content TEXT NOT NULL,
            token_count INTEGER NOT NULL,
            embedding vector(1536) NOT NULL,
            search tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
            UNIQUE (document_id, pdf_page, chunk_index)
        )
        """
    )
    op.execute(
        "CREATE INDEX chunks_embedding_hnsw_idx ON chunks USING hnsw (embedding vector_cosine_ops)"
    )
    op.execute("CREATE INDEX chunks_search_gin_idx ON chunks USING gin (search)")

    op.execute(
        """
        CREATE TABLE daily_usage (
            day DATE PRIMARY KEY,
            question_count INTEGER NOT NULL DEFAULT 0
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS daily_usage")
    op.execute("DROP TABLE IF EXISTS chunks")
    op.execute("DROP TABLE IF EXISTS documents")
