import re
from collections import Counter
from dataclasses import dataclass

import psycopg

# A chunk's section_path is the last heading-like line our extractor saw on
# that page. It is noisy (numbered list items inside the text also match the
# "N. " pattern), so this only recognises genuine chapter numbers 1-10 and
# groups them into a handful of honest, human-readable topics. Anything else
# (most of the document - dense tables, annexes, recommendation boxes) is
# left unclassified rather than guessed at.
_CHAPTER_RE = re.compile(r"^(10|[1-9])\.(?:\s|\d)")

_CHAPTER_TO_GROUP: dict[int, str] = {
    1: "front_matter",
    3: "front_matter",
    2: "executive_summary",
    4: "prevention",
    5: "case_management",
    6: "programme_methods",
    7: "programme_methods",
    8: "programme_methods",
    9: "glossary",
    10: "recommendation_boxes",
}

UNCLASSIFIED = "unclassified"

# Display order also fixes the colour-slot order on the frontend.
GROUP_LABELS: dict[str, str] = {
    "front_matter": "Front matter",
    "executive_summary": "Executive summary",
    "prevention": "Prevention",
    "case_management": "Case management",
    "programme_methods": "Programme delivery & methods",
    "glossary": "Glossary",
    "recommendation_boxes": "Recommendation boxes",
    UNCLASSIFIED: "Reference tables & detailed guidance",
}

GROUP_ORDER: list[str] = [
    "front_matter",
    "executive_summary",
    "prevention",
    "case_management",
    "programme_methods",
    "glossary",
    "recommendation_boxes",
    UNCLASSIFIED,
]


def classify_chapter(section_path: str | None) -> int | None:
    if not section_path:
        return None
    match = _CHAPTER_RE.match(section_path.strip())
    return int(match.group(1)) if match else None


def group_for_chapter(chapter: int | None) -> str:
    if chapter is None:
        return UNCLASSIFIED
    return _CHAPTER_TO_GROUP.get(chapter, UNCLASSIFIED)


@dataclass
class ChunkRow:
    pdf_page: int
    printed_page: int | None
    section_path: str | None
    token_count: int


@dataclass
class PageSummary:
    pdf_page: int
    printed_page: int | None
    chunk_count: int
    token_count: int
    group: str


@dataclass
class GroupSummary:
    group: str
    label: str
    chunk_count: int
    page_count: int
    first_page: int
    last_page: int


@dataclass
class DocumentMap:
    total_pages: int
    total_chunks: int
    pages: list[PageSummary]
    groups: list[GroupSummary]


def build_document_map(rows: list[ChunkRow]) -> DocumentMap:
    """Pure aggregation: one row per chunk in -> per-page + per-group summaries out."""
    by_page: dict[int, list[ChunkRow]] = {}
    for row in rows:
        by_page.setdefault(row.pdf_page, []).append(row)

    pages: list[PageSummary] = []
    group_chunks: Counter[str] = Counter()
    group_pages: dict[str, set[int]] = {name: set() for name in GROUP_ORDER}

    for pdf_page, page_rows in sorted(by_page.items()):
        chapters = Counter(
            c for c in (classify_chapter(r.section_path) for r in page_rows) if c is not None
        )
        dominant_chapter = chapters.most_common(1)[0][0] if chapters else None
        group = group_for_chapter(dominant_chapter)
        printed_pages = Counter(r.printed_page for r in page_rows if r.printed_page is not None)
        printed_page = printed_pages.most_common(1)[0][0] if printed_pages else None

        pages.append(
            PageSummary(
                pdf_page=pdf_page,
                printed_page=printed_page,
                chunk_count=len(page_rows),
                token_count=sum(r.token_count for r in page_rows),
                group=group,
            )
        )
        group_chunks[group] += len(page_rows)
        group_pages[group].add(pdf_page)

    # Fill gaps so the page list is a complete, contiguous 1..total_pages run -
    # a page with no chunks (e.g. a blank or cover page) still gets a slot.
    total_pages = max(by_page) if by_page else 0
    present = {p.pdf_page for p in pages}
    for pdf_page in range(1, total_pages + 1):
        if pdf_page not in present:
            pages.append(
                PageSummary(
                    pdf_page=pdf_page,
                    printed_page=None,
                    chunk_count=0,
                    token_count=0,
                    group=UNCLASSIFIED,
                )
            )
    pages.sort(key=lambda p: p.pdf_page)

    groups: list[GroupSummary] = []
    for name in GROUP_ORDER:
        page_nums = group_pages[name]
        if not page_nums:
            continue
        groups.append(
            GroupSummary(
                group=name,
                label=GROUP_LABELS[name],
                chunk_count=group_chunks[name],
                page_count=len(page_nums),
                first_page=min(page_nums),
                last_page=max(page_nums),
            )
        )

    return DocumentMap(
        total_pages=total_pages,
        total_chunks=len(rows),
        pages=pages,
        groups=groups,
    )


def fetch_document_map(conn: psycopg.Connection) -> DocumentMap | None:
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM documents LIMIT 1")
        if cur.fetchone() is None:
            return None
        cur.execute("SELECT pdf_page, printed_page, section_path, token_count FROM chunks")
        rows = [ChunkRow(*row) for row in cur.fetchall()]
    return build_document_map(rows)
