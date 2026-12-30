import datetime

import psycopg
from pgvector.psycopg import register_vector

from backend.ingest.chunk import ChunkDraft


def connect_with_vector(dsn: str) -> psycopg.Connection:
    conn = psycopg.connect(dsn)
    register_vector(conn)
    return conn


def upsert_document(
    conn: psycopg.Connection,
    title: str,
    version_date: datetime.date,
    source_url: str,
    licence: str,
    sha256: str,
) -> int:
    """Idempotent on sha256: re-ingesting the same PDF reuses the row."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO documents (title, version_date, source_url, licence, sha256)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (sha256) DO UPDATE SET
                title = EXCLUDED.title,
                version_date = EXCLUDED.version_date,
                source_url = EXCLUDED.source_url,
                licence = EXCLUDED.licence
            RETURNING id
            """,
            (title, version_date, source_url, licence, sha256),
        )
        row = cur.fetchone()
        assert row is not None
        return row[0]


def replace_chunks(
    conn: psycopg.Connection,
    document_id: int,
    chunks: list[ChunkDraft],
    embeddings: list[list[float]],
) -> None:
    """Delete this document's existing chunks and insert the freshly
    extracted set, in one transaction. Running ingestion twice on the same
    PDF is then a no-op on row count: same input -> same rows, old rows for
    this document are always cleared first.
    """
    with conn.cursor() as cur:
        cur.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))
        for chunk, embedding in zip(chunks, embeddings):
            cur.execute(
                """
                INSERT INTO chunks
                    (document_id, pdf_page, printed_page, chunk_index,
                     section_path, content, token_count, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    document_id,
                    chunk.pdf_page,
                    chunk.printed_page,
                    chunk.chunk_index,
                    chunk.section_path,
                    chunk.content,
                    chunk.token_count,
                    embedding,
                ),
            )
    conn.commit()
