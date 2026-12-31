import json
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parents[2] / "eval" / "results"


def _latest_raw_file(results_dir: Path) -> Path | None:
    if not results_dir.is_dir():
        return None
    raw_files = sorted(
        (p for p in results_dir.glob("*.json") if not p.stem.endswith("-corrected")),
        key=lambda p: p.name,
    )
    return raw_files[-1] if raw_files else None


def load_latest_evaluation(results_dir: Path = RESULTS_DIR) -> dict | None:
    """Reads the most recent saved eval run as-is - never computes or
    invents a score, only reports what a saved run file already contains.

    Prefers the run's '-corrected' file (ground-truth fixes applied after
    the owner's review, see eval/corrections.py) over the raw file it was
    derived from, but when a corrected file exists, first_run_measures
    carries the raw file's own measures alongside it - so the caller can
    show both, not just the improved one. None when there is no corrected
    file (nothing to compare against).
    """
    latest_raw = _latest_raw_file(results_dir)
    if latest_raw is None:
        return None
    corrected_path = latest_raw.with_name(latest_raw.stem + "-corrected.json")

    raw_run = json.loads(latest_raw.read_text())
    if corrected_path.exists():
        run = json.loads(corrected_path.read_text())
        first_run_measures = raw_run["measures"]
    else:
        run = raw_run
        first_run_measures = None

    return {
        "date": run["timestamp"],
        "git_commit": run["git_commit"],
        "chat_model": run["chat_model"],
        "embedding_model": run["embedding_model"],
        "num_questions": run["num_questions"],
        "measures": run["measures"],
        "failures": run["failures"],
        "first_run_measures": first_run_measures,
    }
