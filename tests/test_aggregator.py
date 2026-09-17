"""Aggregator unit tests — run with: py tests/test_aggregator.py

Plain functions, no test framework. config's artifact paths are pointed at a
temp dir for each test so artifacts/cloud.db and artifacts/dashboard.json are
never touched.
"""
from __future__ import annotations

import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
from cloud.aggregator import load_mock, process_fleet  # noqa: E402
from cloud.db import CloudDB, REQUIRED_KEYS  # noqa: E402
from edge.device import CloudSummary  # noqa: E402
from federated.model import SoftmaxClassifier  # noqa: E402
from federated.server import RoundReport  # noqa: E402


class _PatchedPaths:
    """Point config's artifact paths at a temp dir for the duration."""

    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmp.name, "test.db")
        self.json_path = os.path.join(self._tmp.name, "dashboard.json")
        self._saved = (config.CLOUD_DB_PATH, config.DASHBOARD_DATA_PATH)

    def __enter__(self):
        config.CLOUD_DB_PATH = self.db_path
        config.DASHBOARD_DATA_PATH = self.json_path
        return self

    def __exit__(self, *exc):
        config.CLOUD_DB_PATH, config.DASHBOARD_DATA_PATH = self._saved
        self._tmp.cleanup()


def _fl_server(history: list | None = None):
    return SimpleNamespace(
        global_model=SoftmaxClassifier(seed=config.RANDOM_SEED),
        history=history or [],
    )


def _report(round_no: int, acc: float, eps: float, gate: bool,
            participants: list | None = None) -> RoundReport:
    return RoundReport(
        round=round_no,
        participants=participants or [f"dev-{i}" for i in range(5)],
        regions={"Chennai": 2, "Mumbai": 3},
        global_accuracy=acc,
        epsilon=eps,
        delta=config.DP_DELTA,
        gate_passed=gate,
        updates=[{
            "device": "dev-0", "region": "Chennai", "n_examples": 100,
            "params_sent": 1584, "weight_delta_l2": 0.4, "bias_delta_l2": 0.1,
            "update_l2": 0.41,
        }],
    )


def _short_summary() -> CloudSummary:
    """A CloudSummary whose hour_histogram is malformed (10 elements)."""
    return CloudSummary(
        device_id="phone-X",
        region="Chennai",
        category_totals={"Food": 100.0},
        hour_histogram=[0.0] * 10,
        dow_histogram=[0.0] * 7,
        n_transactions=10,
        total_spend=100.0,
        total_income=200.0,
        anomaly_count=0,
        recurring_monthly=0.0,
        forecast_next_30d=100.0,
        split_events=[],
    )


# --------------------------------------------------------------------------- #
# Test 1 — mock file end-to-end: input -> DB -> round-trip
# --------------------------------------------------------------------------- #
def test_mock_end_to_end():
    with _PatchedPaths() as pp:
        summaries, fl_server = load_mock()
        payload = process_fleet(summaries, fl_server)
        assert payload["round_metrics"]["valid_rounds"] == 3

        db = CloudDB(pp.db_path)
        latest = db.latest_snapshot()
        db.close()
        assert latest is not None
        for key in REQUIRED_KEYS:
            assert key in latest, f"DB snapshot missing required key {key!r}"
        assert latest["fleet_summary"]["gate_pass_rate"] == round(2 / 3, 3)


# --------------------------------------------------------------------------- #
# Test 2 — empty FL history still produces a valid snapshot
# --------------------------------------------------------------------------- #
def test_empty_history_produces_valid_snapshot():
    with _PatchedPaths() as pp:
        summaries, _ = load_mock()
        payload = process_fleet(summaries, _fl_server(history=[]))

        assert payload["federated"]["rounds"] == []
        assert payload["federated"]["no_rounds"] is True
        assert payload["model_package"]["round_completed"] == 0

        db = CloudDB(pp.db_path)
        latest = db.latest_snapshot()
        db.close()
        assert latest is not None
        assert latest["federated"]["rounds"] == []
        assert latest["model_package"]["round_completed"] == 0


# --------------------------------------------------------------------------- #
# Test 3 — all rounds invalid: skipped, but a valid snapshot is still written
# --------------------------------------------------------------------------- #
def test_all_rounds_invalid_produces_valid_snapshot():
    with _PatchedPaths() as pp:
        summaries, _ = load_mock()
        bad = [_report(1, acc=-1.0, eps=0.5, gate=False),
               _report(2, acc=-1.0, eps=1.0, gate=False)]
        payload = process_fleet(summaries, _fl_server(history=bad))

        assert payload["federated"]["rounds"] == []
        assert payload["round_metrics"]["total_rounds"] == 2
        assert payload["round_metrics"]["valid_rounds"] == 0

        db = CloudDB(pp.db_path)
        latest = db.latest_snapshot()
        db.close()
        assert latest is not None
        assert latest["model_package"]["round_completed"] == 0


# --------------------------------------------------------------------------- #
# Test 4 — malformed summary input raises and nothing is written
# --------------------------------------------------------------------------- #
def test_invalid_summary_raises():
    with _PatchedPaths() as pp:
        summaries, _ = load_mock()
        summaries.append(_short_summary())

        raised = False
        try:
            process_fleet(summaries, _fl_server())
        except ValueError as exc:
            raised = True
            assert "hour_histogram" in str(exc), f"unexpected message: {exc}"
        assert raised, "expected ValueError for a 10-element hour_histogram"

        db = CloudDB(pp.db_path)
        assert db.list_snapshots() == [], "rejected input must not be stored"
        db.close()


# --------------------------------------------------------------------------- #
# Test 5 — accuracy trend is derived correctly from round history
# --------------------------------------------------------------------------- #
def test_round_metrics_accuracy_trend():
    with _PatchedPaths() as pp:
        summaries, _ = load_mock()
        history = [_report(1, acc=0.5, eps=1.0, gate=False),
                   _report(2, acc=0.9, eps=2.0, gate=True)]
        payload = process_fleet(summaries, _fl_server(history=history))

        assert payload["round_metrics"]["accuracy_trend"] == "improving"
        assert payload["fleet_summary"]["accuracy_trend"] == "improving"
        assert payload["round_metrics"]["gate_pass_rate"] == 0.5
        assert payload["round_metrics"]["best_accuracy"] == 0.9
        assert payload["round_metrics"]["final_accuracy"] == 0.9


# --------------------------------------------------------------------------- #
# Test 6 — identical input produces identical payloads
# --------------------------------------------------------------------------- #
def test_output_is_deterministic():
    with _PatchedPaths() as pp:
        summaries, fl_server = load_mock()
        a = process_fleet(summaries, fl_server)
        b = process_fleet(summaries, fl_server)

        # Strip run-identity and wall-clock fields. inference_ms is measured
        # with perf_counter — inherently timing-dependent, so it (and the
        # latency flag derived from it) are excluded from the comparison.
        for p in (a, b):
            del p["session_id"]
            del p["generated_at"]
            del p["model_package"]["inference_ms"]
            del p["model_package"]["meets_latency_budget"]
            # Model package: created_at is a timestamp; inference_ms /
            # meets_latency_budget are wall-clock. Weights are compared.
            mpd = p["model_package_data"]
            del mpd["created_at"]
            del mpd["metrics"]["inference_ms"]
            del mpd["metrics"]["meets_latency_budget"]
            if "evaluation_gates" in p and "distilled_latency_ms" in p["evaluation_gates"]:
                del p["evaluation_gates"]["distilled_latency_ms"]

        assert a == b, "same inputs must produce identical payloads"


def main():
    tests = [
        test_mock_end_to_end,
        test_empty_history_produces_valid_snapshot,
        test_all_rounds_invalid_produces_valid_snapshot,
        test_invalid_summary_raises,
        test_round_metrics_accuracy_trend,
        test_output_is_deterministic,
    ]
    for test in tests:
        test()
        print(f"PASS  {test.__name__}")
    print(f"\nAll {len(tests)} tests passed")


if __name__ == "__main__":
    main()