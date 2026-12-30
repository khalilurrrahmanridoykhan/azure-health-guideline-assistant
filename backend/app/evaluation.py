import json
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parents[2] / "eval" / "results"


def _latest_run_file(results_dir: Path) -> Path | None:
    """The most recent run, preferring its '-corrected' file (ground-truth
    fixes applied after the owner's review, see eval/corrections.py) over
    the raw file it was derived from.
    """
    if not results_dir.is_dir():
        return None
    raw_files = sorted(
        (p for p in results_dir.glob("*.json") if not p.stem.endswith("-corrected")),
        key=lambda p: p.name,
    )
    if not raw_files:
        return None
    latest_raw = raw_files[-1]
    corrected = latest_raw.with_name(latest_raw.stem + "-corrected.json")
    return corrected if corrected.exists() else latest_raw


def load_latest_evaluation(results_dir: Path = RESULTS_DIR) -> dict | None:
    """Reads the most recent saved eval run as-is - never computes or
    invents a score, only reports what a saved run file already contains.
    """
    path = _latest_run_file(results_dir)
    if path is None:
        return None
    run = json.loads(path.read_text())
    return {
        "date": run["timestamp"],
        "git_commit": run["git_commit"],
        "chat_model": run["chat_model"],
        "embedding_model": run["embedding_model"],
        "num_questions": run["num_questions"],
        "measures": run["measures"],
        "failures": run["failures"],
    }
