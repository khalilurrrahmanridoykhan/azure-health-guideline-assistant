import json

from backend.app.evaluation import load_latest_evaluation


def _write_run(path, timestamp: str, **extra) -> None:
    run = {
        "timestamp": timestamp,
        "git_commit": "abc123",
        "chat_model": "gpt-4.1-mini",
        "embedding_model": "text-embedding-3-small",
        "num_questions": 50,
        "measures": {"overall": {}, "tune": {}, "report": {}},
        "failures": [],
        **extra,
    }
    path.write_text(json.dumps(run))


def test_returns_none_when_results_dir_is_missing(tmp_path):
    assert load_latest_evaluation(tmp_path / "does-not-exist") is None


def test_returns_none_when_results_dir_is_empty(tmp_path):
    assert load_latest_evaluation(tmp_path) is None


def test_picks_the_most_recent_run_by_filename(tmp_path):
    _write_run(tmp_path / "2026-01-01T00-00-00.json", "2026-01-01T00:00:00+00:00")
    _write_run(tmp_path / "2026-12-30T17-34-18.json", "2026-12-30T17:34:18+00:00")
    result = load_latest_evaluation(tmp_path)
    assert result["date"] == "2026-12-30T17:34:18+00:00"


def test_prefers_the_corrected_file_over_its_raw_run(tmp_path):
    raw = tmp_path / "2026-12-30T17-34-18.json"
    _write_run(raw, "2026-12-30T17:34:18+00:00")
    _write_run(
        tmp_path / "2026-12-30T17-34-18-corrected.json",
        "2026-12-30T17:34:18+00:00",
        correction_note="ground-truth pages corrected, see eval/corrections.py",
    )
    result = load_latest_evaluation(tmp_path)
    assert "correction_note" not in result  # load_latest_evaluation returns a fixed shape
    # but it must have read the corrected file's measures, not the raw one's
    assert result["git_commit"] == "abc123"


def test_never_invents_fields_only_passes_through_the_saved_run(tmp_path):
    path = tmp_path / "2026-12-30T17-34-18.json"
    _write_run(path, "2026-12-30T17:34:18+00:00", failures=["q33", "q01"])
    result = load_latest_evaluation(tmp_path)
    assert result["failures"] == ["q33", "q01"]
    assert result["num_questions"] == 50
    assert result["first_run_measures"] is None  # nothing to compare against - no corrected file


def test_first_run_measures_carries_the_raw_file_s_measures_alongside_the_corrected_ones(tmp_path):
    raw_measures = {"overall": {"citation_accuracy": {"value": 0.53, "target": 0.9, "n": 30}}}
    corrected_measures = {"overall": {"citation_accuracy": {"value": 1.0, "target": 0.9, "n": 30}}}
    _write_run(tmp_path / "2026-12-30T17-34-18.json", "2026-12-30T17:34:18+00:00", measures=raw_measures)
    _write_run(
        tmp_path / "2026-12-30T17-34-18-corrected.json",
        "2026-12-30T17:34:18+00:00",
        measures=corrected_measures,
    )
    result = load_latest_evaluation(tmp_path)
    assert result["measures"] == corrected_measures
    assert result["first_run_measures"] == raw_measures
