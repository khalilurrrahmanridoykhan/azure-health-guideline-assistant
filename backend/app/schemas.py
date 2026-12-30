from typing import Literal

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=5, max_length=500)


class RetrievedChunk(BaseModel):
    chunk_id: int
    pdf_page: int
    printed_page: int | None
    section_path: str | None
    content: str


class ModelClaim(BaseModel):
    """What we ask the model to return for one claim - not yet verified."""

    text: str
    chunk_id: int
    quote: str = Field(max_length=400)  # ~25 words; generous char cap, not a hard word count


class ModelAnswer(BaseModel):
    """The model's full structured response - not yet verified."""

    status: Literal["answered", "not_found"]
    claims: list[ModelClaim]


class VerifiedClaim(BaseModel):
    """A claim that passed the chunk_id + quote-in-content check."""

    text: str
    chunk_id: int
    quote: str
    pdf_page: int
    printed_page: int | None
    section_path: str | None


class AskResponse(BaseModel):
    status: Literal["answered", "not_found"]
    claims: list[VerifiedClaim]


class PageSummarySchema(BaseModel):
    pdf_page: int
    printed_page: int | None
    chunk_count: int
    group: str


class GroupSummarySchema(BaseModel):
    group: str
    label: str
    chunk_count: int
    page_count: int
    first_page: int
    last_page: int


class DocumentMapResponse(BaseModel):
    total_pages: int
    total_chunks: int
    pages: list[PageSummarySchema]
    groups: list[GroupSummarySchema]


class MeasureSchema(BaseModel):
    value: float | None
    target: float
    n: int


class MeasureSetSchema(BaseModel):
    retrieval_hit_at_8: MeasureSchema
    citation_accuracy: MeasureSchema
    answer_correctness: MeasureSchema
    refusal_accuracy: MeasureSchema


class EvaluationSummarySchema(BaseModel):
    date: str
    git_commit: str
    chat_model: str
    embedding_model: str
    num_questions: int
    measures: dict[str, MeasureSetSchema]  # keyed "overall" / "tune" / "report"
    failures: list[str]


class MetaResponse(BaseModel):
    title: str | None
    version_date: str | None
    licence: str | None
    latest_evaluation: EvaluationSummarySchema | None
