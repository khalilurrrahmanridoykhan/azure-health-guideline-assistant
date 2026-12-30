from backend.app.document_map import ChunkRow, build_document_map, classify_chapter


def test_classify_chapter_recognises_level_one_heading():
    assert classify_chapter("2. Executive summary") == 2


def test_classify_chapter_recognises_numbered_subsection():
    assert classify_chapter("4.1.1 Interventions recommended for large-scale deployment") == 4


def test_classify_chapter_ignores_years_and_other_large_numbers():
    assert classify_chapter("2017. During 2013 and 2014 there were no cases") is None


def test_classify_chapter_handles_none_and_blank():
    assert classify_chapter(None) is None
    assert classify_chapter("") is None
    assert classify_chapter("WHO.") is None


def test_build_document_map_groups_pages_by_dominant_chapter():
    rows = [
        ChunkRow(pdf_page=5, printed_page=1, section_path="4.1 Vector control", token_count=100),
        ChunkRow(pdf_page=5, printed_page=1, section_path="4.1 Vector control", token_count=80),
        ChunkRow(pdf_page=6, printed_page=2, section_path=None, token_count=120),
        ChunkRow(pdf_page=7, printed_page=3, section_path="9. Glossary", token_count=50),
    ]
    result = build_document_map(rows)

    assert result.total_pages == 7
    assert result.total_chunks == 4

    page_5 = next(p for p in result.pages if p.pdf_page == 5)
    assert page_5.group == "prevention"
    assert page_5.chunk_count == 2
    assert page_5.token_count == 180

    page_6 = next(p for p in result.pages if p.pdf_page == 6)
    assert page_6.group == "unclassified"

    groups_by_name = {g.group: g for g in result.groups}
    assert groups_by_name["prevention"].chunk_count == 2
    assert groups_by_name["prevention"].page_count == 1
    assert groups_by_name["unclassified"].chunk_count == 1
    assert groups_by_name["glossary"].first_page == 7


def test_build_document_map_empty_input():
    result = build_document_map([])
    assert result.total_pages == 0
    assert result.total_chunks == 0
    assert result.pages == []
    assert result.groups == []
