from pydantic import BaseModel, Field

JUDGE_SYSTEM_PROMPT = """\
You are grading one answer from a RAG system that answers questions about \
the WHO guidelines for malaria.

You will be given a question, a list of expected points (facts the answer \
should contain), and the answer the system actually gave (as a list of \
claims with their quotes). Judge ONLY what is written below - do not use \
outside knowledge of malaria.

Set all_points_present to true only if every expected point is clearly \
supported by the answer. Set contains_wrong_claim to true if any claim in \
the answer contradicts an expected point or states something false relative \
to the expected points. List any expected points that are missing.
"""


class JudgeVerdict(BaseModel):
    all_points_present: bool
    contains_wrong_claim: bool
    missing_points: list[str] = Field(default_factory=list)
    notes: str = ""


def build_judge_message(question: str, expected_points: list[str], answer_claims: list[dict]) -> str:
    points_block = "\n".join(f"- {p}" for p in expected_points)
    if answer_claims:
        claims_block = "\n".join(
            f"- {c['text']} (quote: \"{c['quote']}\", page {c['pdf_page']})" for c in answer_claims
        )
    else:
        claims_block = "(the system gave no claims - it returned not_found)"
    return (
        f"Question: {question}\n\n"
        f"Expected points:\n{points_block}\n\n"
        f"System's answer (claims):\n{claims_block}"
    )
