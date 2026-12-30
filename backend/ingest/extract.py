"""PDF -> per-page text.

pdfplumber/pdfminer was tried first and failed badly on the actual WHO
guideline PDF (MAGICapp/Prince-generated): it recovered only the running
header and footer per page, nothing else. pypdf's default extraction mode
recovers the real body text correctly, including table rows staying on
one line with their header row directly above - verified against this
exact file's dosing tables before relying on it. There is no structural
table API in pypdf, so tables are not split into their own chunk type;
instead, pages that look tabular are flagged (see rule 4 of the build
brief: report suspect pages, don't hide them) so the owner can specifically
check them during manual review.
"""

import re
from dataclasses import dataclass

from pypdf import PdfReader

_HYPHEN_LINEBREAK = re.compile(r"(\w)-\n(\w)")
_STANDALONE_PAGE_NUMBER = re.compile(r"^\s*(\d{1,4})\s*$")
_HEADING_LINE = re.compile(r"^\s*(\d+(\.\d+)*\.?)\s+[A-Z][^.]{0,78}$")


@dataclass
class PageContent:
    pdf_page: int  # 1-indexed physical page
    printed_page: int | None
    text: str  # cleaned prose; table rows remain inline with their header
    suspect_table: bool = False
    heading: str | None = None  # most recent section heading as of this page


def _rejoin_hyphens(text: str) -> str:
    return _HYPHEN_LINEBREAK.sub(r"\1\2", text)


def _guess_printed_page(first_line: str | None, last_line: str | None) -> int | None:
    """Only a line that is nothing but a number counts - e.g. a lone "42"
    on its own line in a header/footer. A number embedded in other text
    ("Annex 3") is not a page number and must not be reported as one.
    """
    for line in (last_line, first_line):
        if not line:
            continue
        match = _STANDALONE_PAGE_NUMBER.match(line.strip())
        if match:
            return int(match.group(1))
    return None


def _find_repeated_lines(raw_page_lines: list[list[str]], min_fraction: float = 0.6) -> set[str]:
    """Lines (e.g. running headers/footers) that recur on most pages, by
    exact text, ignoring purely numeric lines (those are page numbers, not
    headers, and are handled separately).
    """
    from collections import Counter

    counts: Counter[str] = Counter()
    for lines in raw_page_lines:
        candidates = {
            line.strip()
            for line in (lines[:2] + lines[-2:])
            if line.strip() and not line.strip().isdigit()
        }
        counts.update(candidates)

    threshold = max(3, int(len(raw_page_lines) * min_fraction))
    return {line for line, count in counts.items() if count >= threshold}


def _looks_like_heading(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) > 90:
        return False
    if _HEADING_LINE.match(stripped):
        return True
    return stripped.isupper() and 3 <= len(stripped) <= 90


_TABLE_ROW_START = re.compile(r"^\s*[<≤≥>]\s*\d|^\s*\d")


def _page_text_looks_tabular(lines: list[str]) -> bool:
    """pypdf's default extraction collapses a table's original column gaps
    to single spaces, so rows read like "< 5 5 + 60" or "5 to < 15 20 +
    120" - short lines starting with a number or comparator. Several such
    lines on one page -> probably a table; flag it for manual check rather
    than silently trusting or silently dropping it.
    """
    row_like = sum(
        1
        for line in lines
        if len(line.strip()) < 60 and _TABLE_ROW_START.match(line.strip())
    )
    return row_like >= 3


def extract_pages(pdf_path: str) -> list[PageContent]:
    reader = PdfReader(pdf_path)
    raw_pages_lines = [(page.extract_text() or "").split("\n") for page in reader.pages]

    repeated_lines = _find_repeated_lines(raw_pages_lines)

    pages: list[PageContent] = []
    current_heading: str | None = None

    for index, lines in enumerate(raw_pages_lines):
        pdf_page = index + 1
        kept_lines = [line for line in lines if line.strip() not in repeated_lines]

        for line in kept_lines:
            if _looks_like_heading(line):
                current_heading = line.strip()

        printed_page = _guess_printed_page(
            lines[0] if lines else None, lines[-1] if lines else None
        )

        text = _rejoin_hyphens("\n".join(kept_lines))
        suspect_table = _page_text_looks_tabular(kept_lines)

        pages.append(
            PageContent(
                pdf_page=pdf_page,
                printed_page=printed_page,
                text=text,
                suspect_table=suspect_table,
                heading=current_heading,
            )
        )

    return pages
