"""Recompute retrieval_hit_at_8 / citation_accuracy for an existing saved
run against the corrected questions.jsonl, without calling any model again
(the raw answers, judge verdicts and refusal results are untouched - only
the page-matching ground truth changed, see eval/corrections.py).

Usage:
    python -m eval.rescore eval/results/<timestamp>.json
"""

import json
import sys
from pathlib import Path

from eval.run_eval import aggregate, load_questions

QUESTIONS_PATH = Path(__file__).parent / "questions.jsonl"


def rescore(raw_path: Path) -> dict:
    raw = json.loads(raw_path.read_text())
    questions_by_id = {q["id"]: q for q in load_questions(QUESTIONS_PATH)}

    results = []
    for r in raw["results"]:
        q = questions_by_id[r["id"]]
        r = dict(r)
        r["expected_pages"] = q["expected_pages"]
        if r["type"] == "answerable":
            r["retrieval_hit"] = any(p in r["retrieved_pages"] for p in q["expected_pages"])
            r["citation_checks"] = [
                {"pdf_page": c["pdf_page"], "correct": c["pdf_page"] in q["expected_pages"]}
                for c in r["claims"]
            ]
        results.append(r)

    corrected = dict(raw)
    corrected["results"] = results
    corrected.update(aggregate(results))
    corrected["corrected_from"] = raw_path.name
    corrected["correction_note"] = (
        "expected_pages broadened per eval/corrections.py after the owner's review of the "
        "first run found several 'wrong' citations were verbatim restatements of the same "
        "recommendation on another real page, not errors. See eval/corrections.py for the "
        "quoted evidence behind each addition."
    )
    return corrected


def main() -> None:
    raw_path = Path(sys.argv[1])
    corrected = rescore(raw_path)
    out_path = raw_path.with_name(raw_path.stem + "-corrected.json")
    out_path.write_text(json.dumps(corrected, indent=2))
    print(json.dumps(corrected["measures"], indent=2))
    print(f"\nFailures ({len(corrected['failures'])}): {corrected['failures']}")
    print(f"\nSaved to {out_path}")


if __name__ == "__main__":
    main()
