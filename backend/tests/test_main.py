"""HTTP-layer wiring tests. Azure-dependent pieces (the OpenAI client and
the answer model) are faked, per the build brief's CI rule that PRs run
unit tests with a fake model - no Azure access, no cost. The local
Postgres is real (it's free and already running for Phase 2/3 dev work).
"""

import pytest
from fastapi.testclient import TestClient

from backend.app.config import get_settings
from backend.app.db import connect_with_vector
from backend.app.limits import PerIpRateLimiter
from backend.app.main import app, get_answer_model, get_openai_client
from backend.app.retrieval import retrieve_top_chunks
from backend.app.schemas import ModelAnswer, ModelClaim

# Non-zero: pgvector's cosine `<=>` operator is undefined for a zero-norm
# vector and silently drops that row from ORDER BY results, which would
# make retrieve_top_chunks() return nothing for every question.
DUMMY_EMBEDDING = [0.1] * 1536


class _FakeEmbeddingData:
    def __init__(self, embedding: list[float]):
        self.embedding = embedding


class _FakeEmbeddingResponse:
    def __init__(self, n: int):
        self.data = [_FakeEmbeddingData(DUMMY_EMBEDDING) for _ in range(n)]


class _FakeEmbeddings:
    def create(self, model: str, input: list[str]):
        return _FakeEmbeddingResponse(len(input))


class FakeOpenAIClient:
    """Stands in for the real OpenAI client: no Azure call, no cost."""

    def __init__(self):
        self.embeddings = _FakeEmbeddings()

    def with_options(self, **kwargs):
        return self


class FakeAnswerModel:
    def __init__(self, scripted: ModelAnswer | None = None):
        self.scripted = scripted or ModelAnswer(status="not_found", claims=[])

    def ask(self, system_prompt: str, user_message: str) -> ModelAnswer:
        return self.scripted


def _clear_daily_usage() -> None:
    conn = connect_with_vector(get_settings())
    conn.execute("DELETE FROM daily_usage")
    conn.commit()
    conn.close()


@pytest.fixture(autouse=True)
def _clean_slate():
    app.state.rate_limiter = PerIpRateLimiter()
    _clear_daily_usage()
    app.dependency_overrides[get_openai_client] = lambda: FakeOpenAIClient()
    app.dependency_overrides[get_answer_model] = lambda: FakeAnswerModel()
    yield
    app.dependency_overrides.clear()
    _clear_daily_usage()


client = TestClient(app)


def test_health_does_not_touch_db_or_model():
    app.dependency_overrides.clear()  # health must work with nothing wired up
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_reports_db_reachable():
    response = client.get("/api/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_meta_returns_none_latest_evaluation_when_no_run_is_saved(monkeypatch):
    monkeypatch.setattr("backend.app.main.load_latest_evaluation", lambda: None)
    response = client.get("/api/meta")
    assert response.status_code == 200
    body = response.json()
    assert body["title"]
    assert body["latest_evaluation"] is None


def test_meta_faithfully_reports_a_saved_eval_run(monkeypatch):
    measure = {"value": 1.0, "target": 0.9, "n": 35}
    measure_set = {
        "retrieval_hit_at_8": measure,
        "citation_accuracy": measure,
        "answer_correctness": measure,
        "refusal_accuracy": measure,
    }
    saved_run = {
        "date": "2026-12-30T17:34:18.971035+00:00",
        "git_commit": "abc123",
        "chat_model": "gpt-4.1-mini",
        "embedding_model": "text-embedding-3-small",
        "num_questions": 50,
        "measures": {"overall": measure_set, "tune": measure_set, "report": measure_set},
        "failures": ["q33"],
        "first_run_measures": {"overall": measure_set, "tune": measure_set, "report": measure_set},
    }
    monkeypatch.setattr("backend.app.main.load_latest_evaluation", lambda: saved_run)
    response = client.get("/api/meta")
    assert response.status_code == 200
    # the endpoint must pass the saved run through as-is, never recompute or invent it
    assert response.json()["latest_evaluation"] == saved_run


def test_document_map_returns_real_page_and_group_data():
    response = client.get("/api/document-map")
    assert response.status_code == 200
    body = response.json()
    assert body["total_pages"] > 0
    assert body["total_chunks"] > 0
    assert len(body["pages"]) > 0
    labels = {g["label"] for g in body["groups"]}
    assert "Reference tables & detailed guidance" in labels


def test_ask_rejects_question_shorter_than_five_characters():
    response = client.post("/api/ask", json={"question": "hi"})
    assert response.status_code == 422


def test_ask_rejects_question_longer_than_500_characters():
    response = client.post("/api/ask", json={"question": "a" * 501})
    assert response.status_code == 422


def test_ask_returns_not_found_when_fake_model_has_nothing_to_say():
    response = client.post("/api/ask", json={"question": "What is the treatment for malaria?"})
    assert response.status_code == 200
    assert response.json() == {"status": "not_found", "claims": [], "unverified_pages": []}


def test_ask_returns_personal_advice_for_a_personal_treatment_question():
    app.dependency_overrides[get_answer_model] = lambda: FakeAnswerModel(
        ModelAnswer(status="personal_advice", claims=[])
    )
    response = client.post("/api/ask", json={"question": "What dose should I give my son right now?"})
    assert response.status_code == 200
    assert response.json() == {"status": "personal_advice", "claims": [], "unverified_pages": []}


def test_ask_returns_unverified_with_the_real_page_when_a_claim_fails_verification():
    question = "What is the treatment for malaria?"
    conn = connect_with_vector(get_settings())
    # The same dummy embedding FakeOpenAIClient hands back, so this is
    # exactly what the endpoint itself will retrieve for this question.
    retrieved = retrieve_top_chunks(conn, DUMMY_EMBEDDING, question)
    conn.close()
    assert retrieved
    target = retrieved[0]

    app.dependency_overrides[get_answer_model] = lambda: FakeAnswerModel(
        ModelAnswer(
            status="answered",
            claims=[
                ModelClaim(text="fabricated", chunk_id=target.chunk_id, quote="not actually in this chunk")
            ],
        )
    )
    response = client.post("/api/ask", json={"question": question})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "unverified"
    assert body["claims"] == []
    assert body["unverified_pages"] == [target.pdf_page]


def test_ask_per_ip_limit_returns_429_on_the_11th_request():
    for _ in range(10):
        response = client.post("/api/ask", json={"question": "What is the treatment?"})
        assert response.status_code == 200

    eleventh = client.post("/api/ask", json={"question": "What is the treatment?"})
    assert eleventh.status_code == 429


def test_ask_rate_limit_key_trusts_only_the_last_x_forwarded_for_hop():
    """Behind Container Apps' ingress, X-Forwarded-For's last entry is the
    one the proxy itself appended - trustworthy. Anything earlier is
    whatever the visitor's own request claimed, so a client can't dodge
    its own limit by varying a forged leftmost entry while its real
    (trusted, last) address stays the same.
    """
    for i in range(10):
        response = client.post(
            "/api/ask",
            json={"question": "What is the treatment?"},
            headers={"X-Forwarded-For": f"9.9.9.{i}, 203.0.113.7"},
        )
        assert response.status_code == 200

    eleventh = client.post(
        "/api/ask",
        json={"question": "What is the treatment?"},
        headers={"X-Forwarded-For": "9.9.9.254, 203.0.113.7"},
    )
    assert eleventh.status_code == 429

    # A different real (trusted, last-hop) client is unaffected, even
    # with a forged leftmost entry that happens to match the blocked one.
    other_client = client.post(
        "/api/ask",
        json={"question": "What is the treatment?"},
        headers={"X-Forwarded-For": "9.9.9.1, 198.51.100.3"},
    )
    assert other_client.status_code == 200


def test_ask_daily_limit_returns_429_once_the_cap_is_reached(monkeypatch):
    from backend.app import config

    original = config.get_settings()
    patched = original.model_copy(update={"daily_question_limit": 1})
    app.dependency_overrides[config.get_settings] = lambda: patched

    first = client.post("/api/ask", json={"question": "What is the treatment?"})
    assert first.status_code == 200

    second = client.post("/api/ask", json={"question": "What is the treatment?"})
    assert second.status_code == 429
