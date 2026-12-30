import argparse
import datetime
import hashlib
import sys

from backend.app.azure_client import build_openai_client
from backend.app.config import get_settings
from backend.ingest.chunk import ChunkDraft, chunk_page
from backend.ingest.embed import embed_texts
from backend.ingest.extract import extract_pages
from backend.ingest.store import connect_with_vector, replace_chunks, upsert_document

DEFAULT_TITLE = "WHO Guidelines for Malaria"
DEFAULT_SOURCE_URL = "https://who.int/publications/i/item/guidelines-for-malaria"
DEFAULT_LICENCE = "CC BY-NC-SA 3.0 IGO"
DEFAULT_VERSION_DATE = datetime.date(2026, 9, 10)


def _sha256_of(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest the WHO malaria guideline PDF.")
    parser.add_argument("--pdf", required=True, help="Path to the WHO guideline PDF")
    parser.add_argument("--title", default=DEFAULT_TITLE)
    parser.add_argument("--source-url", default=DEFAULT_SOURCE_URL)
    parser.add_argument("--licence", default=DEFAULT_LICENCE)
    parser.add_argument(
        "--version-date",
        default=DEFAULT_VERSION_DATE,
        type=lambda s: datetime.date.fromisoformat(s),
        help="ISO date, e.g. 2026-09-10",
    )
    args = parser.parse_args(argv)

    settings = get_settings()

    print(f"Reading: {args.pdf}")
    sha256 = _sha256_of(args.pdf)
    pages = extract_pages(args.pdf)
    print(f"Pages read: {len(pages)}")

    empty_pages = [p.pdf_page for p in pages if not p.text.strip()]
    suspect_pages = [p.pdf_page for p in pages if p.suspect_table]

    chunk_drafts: list[ChunkDraft] = []
    for page in pages:
        chunk_drafts.extend(
            chunk_page(page.pdf_page, page.printed_page, page.text, page.heading)
        )

    if not chunk_drafts:
        print("No chunks produced; nothing to embed or store.")
        return 1

    print(f"Chunks: {len(chunk_drafts)}")
    print("Embedding...")
    client = build_openai_client(settings)
    embeddings = embed_texts(client, settings.embedding_deployment, [c.content for c in chunk_drafts])

    token_counts = [c.token_count for c in chunk_drafts]

    print("Storing in database...")
    conn = connect_with_vector(
        f"host={settings.database_host} port={settings.database_port} "
        f"dbname={settings.database_name} user={settings.database_user} "
        f"password={settings.database_password}"
    )
    try:
        document_id = upsert_document(
            conn, args.title, args.version_date, args.source_url, args.licence, sha256
        )
        replace_chunks(conn, document_id, chunk_drafts, embeddings)
    finally:
        conn.close()

    print("\n--- Ingestion report ---")
    print(f"Pages read: {len(pages)}")
    print(f"Empty pages: {empty_pages or 'none'}")
    print(f"Chunks: {len(chunk_drafts)}")
    print(f"Token range: {min(token_counts)}-{max(token_counts)}")
    print(f"Pages with suspect table extraction: {suspect_pages or 'none'}")
    print(f"Document id: {document_id}, sha256: {sha256}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
