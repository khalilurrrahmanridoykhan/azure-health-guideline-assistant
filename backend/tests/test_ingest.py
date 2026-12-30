from backend.ingest.chunk import TARGET_MAX_TOKENS, chunk_page
from backend.ingest.extract import (
    _find_repeated_lines,
    _guess_printed_page,
    _looks_like_heading,
    _page_text_looks_tabular,
    _rejoin_hyphens,
)


def test_rejoin_hyphens_across_linebreak():
    assert _rejoin_hyphens("the dosing sched-\nule for children") == (
        "the dosing schedule for children"
    )


def test_rejoin_hyphens_leaves_real_hyphens_alone():
    assert _rejoin_hyphens("artemisinin-based combination") == "artemisinin-based combination"


def test_guess_printed_page_from_last_line():
    assert _guess_printed_page("Guidelines for malaria", "42") == 42


def test_guess_printed_page_none_when_no_digits():
    assert _guess_printed_page("Guidelines for malaria", "Annex 3") is None


def test_find_repeated_lines_detects_running_header():
    pages = [
        ["WHO Guidelines for malaria", "Some body text", "more text", "3"],
        ["WHO Guidelines for malaria", "Other body text", "more text", "4"],
        ["WHO Guidelines for malaria", "Yet more text", "more text", "5"],
    ]
    repeated = _find_repeated_lines(pages, min_fraction=0.6)
    assert "WHO Guidelines for malaria" in repeated
    assert "3" not in repeated  # pure page numbers are excluded, not treated as headers


def test_looks_like_heading_numbered():
    assert _looks_like_heading("3.2 Treatment of severe malaria")


def test_looks_like_heading_rejects_long_prose():
    long_line = "This is a long sentence that happens to not be a heading at all here."
    assert not _looks_like_heading(long_line)


def test_page_text_looks_tabular_flags_dosing_rows():
    # Real shape of a dosing table after pypdf's default extraction
    # (verified against the actual WHO PDF): single-space separated,
    # each row starting with a number or comparator.
    lines = [
        "Body weight (kg) Dose (mg) of artemether + lumefantrine given twice daily for 3 days",
        "< 5 5 + 60",
        "5 to < 15 20 + 120",
        "15 to < 25 40 + 240",
        "25 to < 35 60 + 360",
        "\u2265 35 80 + 480",
    ]
    assert _page_text_looks_tabular(lines)


def test_page_text_looks_tabular_false_for_prose():
    lines = [
        "Malaria is a life-threatening disease caused by parasites",
        "that are transmitted to people through the bites of infected",
        "female Anopheles mosquitoes.",
    ]
    assert not _page_text_looks_tabular(lines)


def test_chunk_page_splits_long_prose_within_token_budget():
    text = " ".join(f"word{i}" for i in range(1200))
    chunks = chunk_page(1, None, text, "1 Introduction")
    assert len(chunks) > 1
    for c in chunks:
        assert c.token_count <= TARGET_MAX_TOKENS + 5  # small slack for the last word added
        assert c.pdf_page == 1
        assert c.section_path == "1 Introduction"


def test_chunk_page_keeps_table_rows_with_header_on_one_line():
    # pypdf's extraction already keeps a table's header and rows as
    # consecutive lines (verified against the real WHO PDF); chunking
    # just must not mangle that when the whole page fits one chunk.
    text = "Body weight (kg) Dose (mg)\n< 5 20\n5 to < 15 40"
    chunks = chunk_page(10, 7, text, "Annex: dosing")
    assert len(chunks) == 1
    chunk = chunks[0]
    assert "Body weight (kg) Dose (mg)" in chunk.content
    assert "5 to < 15 40" in chunk.content
    assert chunk.pdf_page == 10
    assert chunk.printed_page == 7
    assert chunk.section_path == "Annex: dosing"


def test_chunk_page_empty_input_produces_no_chunks():
    assert chunk_page(1, None, "", None) == []
