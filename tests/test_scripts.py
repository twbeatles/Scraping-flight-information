import subprocess
import sys

from scripts.live_smoke_search import _violates_smoke_thresholds


def test_live_smoke_script_help_runs_from_repo_root():
    completed = subprocess.run(
        [sys.executable, "scripts/live_smoke_search.py", "--help"],
        capture_output=True,
        text=True,
        timeout=20,
    )

    assert completed.returncode == 0
    assert "Run manual live smoke searches." in completed.stdout


def test_live_smoke_threshold_detects_cap_and_stale_manual_reason():
    summary = {
        "route": "ICN->NRT",
        "result_count": 1,
        "manual_reason": "international_api_failed",
        "cleanup_ok": True,
        "metrics": {"fetched_pages": 51},
    }

    assert _violates_smoke_thresholds(summary, page_cap=50) is True


def test_live_smoke_threshold_accepts_clean_summary():
    summary = {
        "route": "ICN->NRT",
        "result_count": 1,
        "manual_reason": "",
        "cleanup_ok": True,
        "metrics": {"fetched_pages": 50},
    }

    assert _violates_smoke_thresholds(summary, page_cap=50) is False


def test_perf_benchmark_smoke_runs_small():
    """B-1 regression: filter benchmark dummy must track MainWindow API."""

    from scripts.perf_benchmark import benchmark_apply_filter, benchmark_db_cache

    filter_stats = benchmark_apply_filter(rows=50, runs=2)
    assert filter_stats["filtered_rows"] >= 0

    db_stats = benchmark_db_cache(rows=10, runs=1)
    assert db_stats["save_median"] >= 0
    assert db_stats["load_median"] >= 0
