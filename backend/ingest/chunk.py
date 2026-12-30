"""Page text -> chunks of ~300-500 tokens, ~50 overlap, never crossing a
page boundary. Table rows stay with their header because the extractor
already keeps them on consecutive lines; chunking just avoids splitting
mid-table where possible by preferring word-boundary windows.
"""

from dataclasses import dataclass

import tiktoken

TARGET_MIN_TOKENS = 300
TARGET_MAX_TOKENS = 500
OVERLAP_TOKENS = 50

_encoding = tiktoken.encoding_for_model("text-embedding-3-small")


@dataclass
class ChunkDraft:
    pdf_page: int
    printed_page: int | None
    chunk_index: int
    section_path: str | None
    content: str
    token_count: int


def _split_prose(text: str) -> list[str]:
    """Greedy token-windowed split with overlap, on word boundaries."""
    words = text.split()
    if not words:
        return []

    pieces: list[str] = []
    start = 0
    while start < len(words):
        end = start
        piece_words: list[str] = []
        token_count = 0
        while end < len(words) and token_count < TARGET_MAX_TOKENS:
            piece_words.append(words[end])
            token_count = len(_encoding.encode(" ".join(piece_words)))
            end += 1
        pieces.append(" ".join(piece_words))
        if end >= len(words):
            break
        # step back by roughly OVERLAP_TOKENS worth of words for the next window
        overlap_words = 0
        back = end
        token_count = 0
        while back > start and token_count < OVERLAP_TOKENS:
            back -= 1
            token_count = len(_encoding.encode(" ".join(words[back:end])))
            overlap_words += 1
        start = max(start + 1, end - overlap_words)
    return pieces


def chunk_page(
    pdf_page: int,
    printed_page: int | None,
    text: str,
    heading: str | None,
) -> list[ChunkDraft]:
    chunks: list[ChunkDraft] = []
    for chunk_index, piece in enumerate(_split_prose(text)):
        if not piece.strip():
            continue
        chunks.append(
            ChunkDraft(
                pdf_page=pdf_page,
                printed_page=printed_page,
                chunk_index=chunk_index,
                section_path=heading,
                content=piece,
                token_count=len(_encoding.encode(piece)),
            )
        )
    return chunks
