"""CI-only: seeds a tiny, entirely synthetic document + chunks so
test_main.py's /api/meta and /api/document-map tests have something to
read. Never the WHO guideline's real text (build brief rule 6) - every
string below is made up for this fixture.

Run after `alembic upgrade head` against a fresh database, before pytest:

    python -m backend.scripts.seed_ci_fixture
"""

from backend.app.config import get_settings
from backend.app.db import connect_with_vector

FIXTURE_CHUNKS = [
    (1, 1, "1. Introduction", "This is placeholder text for the CI test fixture, section one."),
    (1, 1, "1. Introduction", "A second placeholder passage on the same page, for chunk_count > 1."),
    (2, 2, None, "An unclassified placeholder page with no detected heading."),
]


def main() -> int:
    settings = get_settings()
    conn = connect_with_vector(settings)
    with conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM chunks")
            cur.execute("DELETE FROM documents")
            cur.execute(
                """
                INSERT INTO documents (title, version_date, source_url, licence, sha256)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    "CI Test Fixture Document",
                    "2026-01-01",
                    "https://example.invalid/fixture",
                    "CC0",
                    "0" * 64,
                ),
            )
            row = cur.fetchone()
            assert row is not None
            (document_id,) = row

            # Non-zero: pgvector's cosine `<=>` operator is undefined for a
            # zero-norm vector and silently drops that row from ORDER BY
            # results, which would make every retrieval query return nothing.
            dummy_vector = [0.1] * 1536
            for index, (pdf_page, printed_page, section_path, content) in enumerate(FIXTURE_CHUNKS):
                cur.execute(
                    """
                    INSERT INTO chunks
                        (document_id, pdf_page, printed_page, chunk_index, section_path,
                         content, token_count, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (document_id, pdf_page, printed_page, index, section_path, content, 12, dummy_vector),
                )
    conn.close()
    print(f"Seeded document_id={document_id} with {len(FIXTURE_CHUNKS)} chunks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
