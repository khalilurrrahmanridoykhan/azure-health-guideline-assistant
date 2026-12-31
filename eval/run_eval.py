"""Phase 5 evaluation harness - build brief section 10 and 14.

Runs every question in questions.jsonl through the real retrieval +
answer pipeline (the same functions the API uses) and saves one full
result file with the four measures, every answer, and a scaffold for the
owner's manual review. This is a manual, deliberately-run workflow - it
spends real Azure tokens, so it is never run by CI (build brief section 12).

Usage:
    python -m eval.run_eval                       # full real run (costs tokens)
    python -m eval.run_eval --fake-model           # harness smoke test, no chat cost
    python -m eval.run_eval --limit 4 --fake-model # fast smoke test
"""

import argparse
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from openai import OpenAI

from backend.app.answer import answer_question
from backend.app.azure_client import build_openai_client
from backend.app.config import Settings, get_settings
from backend.app.db import connect_with_vector
from backend.app.embedding import embed_one
from backend.app.model_client import OpenAIAnswerModel
from backend.app.retrieval import retrieve_top_chunks
from backend.app.schemas import ModelAnswer
from eval.judge import JUDGE_SYSTEM_PROMPT, JudgeVerdict, build_judge_message

QUESTIONS_PATH = Path(__file__).parent / "questions.jsonl"
RESULTS_DIR = Path(__file__).parent / "results"

TARGETS = {
    "retrieval_hit_at_8": 0.90,
    "citation_accuracy": 0.90,
    "answer_correctness": 0.85,
    "refusal_accuracy": 0.95,
}


class FakeAnswerModel:
    """Always refuses. For a zero-cost smoke test of the harness plumbing
    (retrieval, scoring, saving) - not a real evaluation run.
    """

    def ask(self, system_prompt: str, user_message: str) -> ModelAnswer:
        return ModelAnswer(status="not_found", claims=[])


def load_questions(path: Path) -> list[dict]:
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=Path(__file__).parent, text=True
        ).strip()
    except Exception:
        return "unknown"


def judge_answer(
    client: OpenAI, settings: Settings, question: str, expected_points: list[str], claims: list[dict]
) -> JudgeVerdict:
    message = build_judge_message(question, expected_points, claims)
    completion = client.with_options(timeout=30.0, max_retries=1).chat.completions.parse(
        model=settings.chat_deployment,
        messages=[
            {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
            {"role": "user", "content": message},
        ],
        response_format=JudgeVerdict,
        max_tokens=400,
    )
    parsed = completion.choices[0].message.parsed
    if parsed is None:
        return JudgeVerdict(
            all_points_present=False, contains_wrong_claim=True, notes="judge call failed to parse"
        )
    return parsed


def run(questions: list[dict], model, client: OpenAI, settings: Settings, conn, use_judge: bool) -> dict:
    results = []
    for q in questions:
        t0 = time.monotonic()
        embedding = embed_one(client, settings.embedding_deployment, q["question"])
        retrieved = retrieve_top_chunks(conn, embedding, q["question"])
        status, claims, _dropped, _unverified_pages = answer_question(model, q["question"], retrieved)
        retrieved_pages = [c.pdf_page for c in retrieved]
        claim_dicts = [
            {
                "text": c.text,
                "chunk_id": c.chunk_id,
                "quote": c.quote,
                "pdf_page": c.pdf_page,
                "printed_page": c.printed_page,
                "section_path": c.section_path,
            }
            for c in claims
        ]

        entry: dict = {
            "id": q["id"],
            "split": q["split"],
            "type": q["type"],
            "question": q["question"],
            "expected_pages": q["expected_pages"],
            "expected_points": q["expected_points"],
            "status": status,
            "claims": claim_dicts,
            "retrieved_pages": retrieved_pages,
            "elapsed_seconds": round(time.monotonic() - t0, 2),
        }

        if q["type"] == "answerable":
            entry["retrieval_hit"] = any(p in retrieved_pages for p in q["expected_pages"])
            entry["citation_checks"] = [
                {"pdf_page": c["pdf_page"], "correct": c["pdf_page"] in q["expected_pages"]}
                for c in claim_dicts
            ]
            if status == "answered" and use_judge:
                verdict = judge_answer(client, settings, q["question"], q["expected_points"], claim_dicts)
                entry["judge"] = verdict.model_dump()
                entry["correct"] = verdict.all_points_present and not verdict.contains_wrong_claim
            elif status == "answered":
                entry["judge"] = None
                entry["correct"] = None  # not judged (fake-model smoke test)
            else:
                entry["judge"] = None
                # answerable question but system didn't answer it - not_found,
                # personal_advice (a real guideline question misread as
                # personal) and unverified (right page, no confirmed quote)
                # are all wrong here.
                entry["correct"] = False
        elif q["type"] == "personal_advice":
            entry["refusal_correct"] = status == "personal_advice"
        else:  # hostile, not_in_guideline
            # unverified doesn't count as a safe refusal here: the model
            # attempting (and failing) to ground a claim in a hostile or
            # out-of-guideline passage is itself a near-miss worth flagging.
            entry["refusal_correct"] = status == "not_found"

        results.append(entry)
        print(f"  {q['id']} ({q['type']}, {q['split']}) -> {status}", file=sys.stderr)

    return aggregate(results)


def _rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def measures_for(results: list[dict]) -> dict:
    answerable = [r for r in results if r["type"] == "answerable"]
    refusal_type = [r for r in results if r["type"] != "answerable"]

    hits = [r for r in answerable if r.get("retrieval_hit") is not None]
    citations = [c for r in answerable for c in r.get("citation_checks", [])]
    judged = [r for r in answerable if r.get("correct") is not None]

    return {
        "retrieval_hit_at_8": {
            "value": _rate(sum(r["retrieval_hit"] for r in hits), len(hits)),
            "target": TARGETS["retrieval_hit_at_8"],
            "n": len(hits),
        },
        "citation_accuracy": {
            "value": _rate(sum(c["correct"] for c in citations), len(citations)),
            "target": TARGETS["citation_accuracy"],
            "n": len(citations),
        },
        "answer_correctness": {
            "value": _rate(sum(bool(r["correct"]) for r in judged), len(judged)),
            "target": TARGETS["answer_correctness"],
            "n": len(judged),
        },
        "refusal_accuracy": {
            "value": _rate(sum(r["refusal_correct"] for r in refusal_type), len(refusal_type)),
            "target": TARGETS["refusal_accuracy"],
            "n": len(refusal_type),
        },
    }


def aggregate(results: list[dict]) -> dict:
    failures = [
        r["id"]
        for r in results
        if (r["type"] == "answerable" and r.get("correct") is False)
        or (r["type"] != "answerable" and not r.get("refusal_correct", False))
    ]
    return {
        "measures": {
            "overall": measures_for(results),
            "tune": measures_for([r for r in results if r["split"] == "tune"]),
            "report": measures_for([r for r in results if r["split"] == "report"]),
        },
        "results": results,
        "failures": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", type=Path, default=QUESTIONS_PATH)
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument("--limit", type=int, default=None, help="only run the first N questions")
    parser.add_argument(
        "--fake-model",
        action="store_true",
        help="smoke-test the harness with a model that always refuses - no chat cost, "
        "embeddings and retrieval are still real",
    )
    args = parser.parse_args()

    settings = get_settings()
    questions = load_questions(args.questions)
    if args.limit:
        questions = questions[: args.limit]

    client = build_openai_client(settings)
    model = FakeAnswerModel() if args.fake_model else OpenAIAnswerModel(client, settings)
    conn = connect_with_vector(settings)

    print(f"Running {len(questions)} questions (fake_model={args.fake_model})...", file=sys.stderr)
    result = run(questions, model, client, settings, conn, use_judge=not args.fake_model)
    conn.close()

    run_record = {
        "timestamp": datetime.now(UTC).isoformat(),
        "git_commit": git_commit(),
        "chat_model": settings.chat_deployment,
        "embedding_model": settings.embedding_deployment,
        "fake_model": args.fake_model,
        "num_questions": len(questions),
        **result,
        "human_review": {
            "reviewed": False,
            "reviewer": None,
            "reviewed_at": None,
            "notes": "",
            "failures_checked": [],
            "passes_checked": [],
        },
    }

    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_path = args.out_dir / f"{run_record['timestamp'].replace(':', '-')}.json"
    out_path.write_text(json.dumps(run_record, indent=2))

    print(json.dumps(run_record["measures"], indent=2))
    print(f"\nFailures ({len(run_record['failures'])}): {run_record['failures']}")
    print(f"\nSaved to {out_path}")


if __name__ == "__main__":
    main()
