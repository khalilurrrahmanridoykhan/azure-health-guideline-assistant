from collections.abc import Generator
from pathlib import Path

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from openai import OpenAI

from backend.app.answer import AnswerModel, answer_question
from backend.app.azure_client import build_openai_client
from backend.app.config import Settings, get_settings
from backend.app.db import connect_with_vector
from backend.app.document_map import fetch_document_map
from backend.app.embedding import embed_one
from backend.app.evaluation import load_latest_evaluation
from backend.app.limits import PerIpRateLimiter, check_and_increment_daily_usage
from backend.app.model_client import OpenAIAnswerModel
from backend.app.retrieval import retrieve_top_chunks
from backend.app.schemas import (
    AskRequest,
    AskResponse,
    DocumentMapResponse,
    GroupSummarySchema,
    MetaResponse,
    PageSummarySchema,
)

app = FastAPI(title="Health Guideline Assistant API")
app.state.rate_limiter = PerIpRateLimiter()


def get_db_connection(
    settings: Settings = Depends(get_settings),
) -> Generator[psycopg.Connection, None, None]:
    conn = connect_with_vector(settings)
    try:
        yield conn
    finally:
        conn.close()


def get_openai_client(settings: Settings = Depends(get_settings)) -> OpenAI:
    return build_openai_client(settings)


def get_answer_model(
    settings: Settings = Depends(get_settings), client: OpenAI = Depends(get_openai_client)
) -> AnswerModel:
    return OpenAIAnswerModel(client, settings)


def get_rate_limiter(request: Request) -> PerIpRateLimiter:
    return request.app.state.rate_limiter


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/ready")
def ready(conn: psycopg.Connection = Depends(get_db_connection)) -> dict:
    with conn.cursor() as cur:
        cur.execute("SELECT 1")
    return {"status": "ready"}


@app.get("/api/meta", response_model=MetaResponse)
def meta(conn: psycopg.Connection = Depends(get_db_connection)) -> dict:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT title, version_date, licence FROM documents ORDER BY ingested_at DESC LIMIT 1"
        )
        row = cur.fetchone()
    # Reports exactly what the latest saved eval run file contains, or None
    # if no run has been saved yet - never computed or invented here.
    latest_evaluation = load_latest_evaluation()
    if row is None:
        return {
            "title": None,
            "version_date": None,
            "licence": None,
            "latest_evaluation": latest_evaluation,
        }
    title, version_date, licence = row
    return {
        "title": title,
        "version_date": version_date.isoformat(),
        "licence": licence,
        "latest_evaluation": latest_evaluation,
    }


@app.get("/api/document-map", response_model=DocumentMapResponse)
def document_map(conn: psycopg.Connection = Depends(get_db_connection)) -> DocumentMapResponse:
    result = fetch_document_map(conn)
    if result is None:
        raise HTTPException(status_code=404, detail="No document has been ingested yet.")
    return DocumentMapResponse(
        total_pages=result.total_pages,
        total_chunks=result.total_chunks,
        pages=[
            PageSummarySchema(
                pdf_page=p.pdf_page,
                printed_page=p.printed_page,
                chunk_count=p.chunk_count,
                group=p.group,
            )
            for p in result.pages
        ],
        groups=[
            GroupSummarySchema(
                group=g.group,
                label=g.label,
                chunk_count=g.chunk_count,
                page_count=g.page_count,
                first_page=g.first_page,
                last_page=g.last_page,
            )
            for g in result.groups
        ],
    )


@app.post("/api/ask", response_model=AskResponse)
def ask(
    body: AskRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
    client: OpenAI = Depends(get_openai_client),
    model: AnswerModel = Depends(get_answer_model),
    conn: psycopg.Connection = Depends(get_db_connection),
    rate_limiter: PerIpRateLimiter = Depends(get_rate_limiter),
) -> AskResponse:
    client_ip = request.client.host if request.client else "unknown"

    if not rate_limiter.allow(client_ip):
        raise HTTPException(status_code=429, detail="Too many requests, try again shortly.")

    if not check_and_increment_daily_usage(conn, settings.daily_question_limit):
        raise HTTPException(status_code=429, detail="Daily question limit reached.")

    query_embedding = embed_one(client, settings.embedding_deployment, body.question)
    retrieved = retrieve_top_chunks(conn, query_embedding, body.question)
    status, claims = answer_question(model, body.question, retrieved)
    return AskResponse(status=status, claims=claims)


# The frontend's static export, copied into the image alongside the backend
# (see Dockerfile). Mounted last so it never shadows an /api/* route above;
# absent in local dev/tests, where only the API is run.
_FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend" / "out"
if _FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=_FRONTEND_DIR, html=True), name="frontend")
