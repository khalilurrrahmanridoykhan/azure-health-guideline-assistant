import psycopg
from pgvector import Vector

from backend.app.schemas import RetrievedChunk

VECTOR_CANDIDATES = 20
TEXT_CANDIDATES = 20
FINAL_COUNT = 8
RRF_K = 60  # standard reciprocal-rank-fusion constant


def _vector_search(conn: psycopg.Connection, query_embedding: list[float]) -> list[int]:
    """Chunk ids ranked best-first by cosine distance."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM chunks ORDER BY embedding <=> %s LIMIT %s",
            (Vector(query_embedding), VECTOR_CANDIDATES),
        )
        return [row[0] for row in cur.fetchall()]


def _text_search(conn: psycopg.Connection, question: str) -> list[int]:
    """Chunk ids ranked best-first by full-text search rank. Empty if no
    row matches the query's terms at all.
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id FROM chunks
            WHERE search @@ plainto_tsquery('english', %(q)s)
            ORDER BY ts_rank(search, plainto_tsquery('english', %(q)s)) DESC
            LIMIT %(limit)s
            """,
            {"q": question, "limit": TEXT_CANDIDATES},
        )
        return [row[0] for row in cur.fetchall()]


def _reciprocal_rank_fusion(*ranked_lists: list[int]) -> list[int]:
    scores: dict[int, float] = {}
    for ranked in ranked_lists:
        for rank, chunk_id in enumerate(ranked, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank)
    return [chunk_id for chunk_id, _ in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)]


def _fetch_chunks(conn: psycopg.Connection, chunk_ids: list[int]) -> list[RetrievedChunk]:
    if not chunk_ids:
        return []
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, pdf_page, printed_page, section_path, content
            FROM chunks WHERE id = ANY(%s)
            """,
            (chunk_ids,),
        )
        by_id = {
            row[0]: RetrievedChunk(
                chunk_id=row[0],
                pdf_page=row[1],
                printed_page=row[2],
                section_path=row[3],
                content=row[4],
            )
            for row in cur.fetchall()
        }
    return [by_id[cid] for cid in chunk_ids if cid in by_id]


def retrieve_top_chunks(
    conn: psycopg.Connection, query_embedding: list[float], question: str
) -> list[RetrievedChunk]:
    vector_ranked = _vector_search(conn, query_embedding)
    text_ranked = _text_search(conn, question)
    merged = _reciprocal_rank_fusion(vector_ranked, text_ranked)[:FINAL_COUNT]
    return _fetch_chunks(conn, merged)
