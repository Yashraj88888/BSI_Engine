"""Insights unit tests — run with: py tests/test_insights.py

Plain functions, no test framework. Calls build_insights() directly with
hand-built CloudSummary / RoundReport objects — no DB, no simulate run.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cloud.insights import build_insights  # noqa: E402
from cloud.distill import DistillReport  # noqa: E402
from edge.device import CloudSummary  # noqa: E402
from federated.server import RoundReport  # noqa: E402

INSIGHT_KEYS = [
    "schema_version", "generated_at", "model_package", "fleet", "fleet_summary",
    "category_breakdown", "time_of_day", "day_of_week", "regions",
    "graph_metrics", "federated", "federated_exchange",
]

FLEET_SUMMARY_FIELDS = [
    "accuracy_trend", "budget_health", "gate_pass_rate", "peak_spend_hour",
    "peak_spend_day", "top_category", "savings_rate",
]


def _summary(device_id: str = "phone-A", region: str = "Chennai",
             spend: float = 10000.0, income: float = 12000.0,
             hour: list | None = None, dow: list | None = None) -> CloudSummary:
    hh = hour if hour is not None else [0.0] * 24
    dh = dow if dow is not None else [0.0] * 7
    return CloudSummary(
        device_id=device_id,
        region=region,
        category_totals={"Food": 4000.0, "Rent": 6000.0},
        hour_histogram=hh,
        dow_histogram=dh,
        n_transactions=100,
        total_spend=spend,
        total_income=income,
        anomaly_count=1,
        recurring_monthly=2000.0,
        forecast_next_30d=11000.0,
        split_events=[],
    )


def _report(round_no: int, acc: float, eps: float, gate: bool) -> RoundReport:
    return RoundReport(
        round=round_no,
        participants=[f"dev-{i}" for i in range(5)],
        regions={"Chennai": 2, "Mumbai": 3},
        global_accuracy=acc,
        epsilon=eps,
        delta=1e-5,
        gate_passed=gate,
        updates=[{
            "device": "dev-0", "region": "Chennai", "n_examples": 100,
            "params_sent": 1584, "weight_delta_l2": 0.4, "bias_delta_l2": 0.1,
            "update_l2": 0.41,
        }],
    )


def _distill() -> DistillReport:
    return DistillReport(agreement=0.9, inference_ms=0.02, temperature=3.0)


def _graph_features() -> dict:
    return {
        "participants": 2, "split_events": 1, "total_volume": 450.0,
        "reciprocity": 0.5, "avg_settlement_days": 1.0,
        "top_settlers": [{"device": "phone-A", "settled_amount": 450.0}],
        "unsettled_ratio": 0.5,
    }


def _round_metrics(**overrides) -> dict:
    m = {
        "total_rounds": 2, "valid_rounds": 2, "gate_pass_rate": 0.5,
        "accuracy_trend": "stable", "best_accuracy": 0.9, "worst_accuracy": 0.5,
        "final_accuracy": 0.9, "final_epsilon": 2.0, "budget_exhausted": False,
        "region_participation": {"Chennai": 4, "Mumbai": 6},
    }
    m.update(overrides)
    return m


# --------------------------------------------------------------------------- #
# Test 1 — normal inputs: all keys present, fleet_summary fully populated
# --------------------------------------------------------------------------- #
def test_normal_build_insights():
    hour = [0.0] * 24
    hour[14] = 5000.0
    dow = [0.0] * 7
    dow[5] = 4000.0  # Saturday
    summaries = [_summary(hour=hour, dow=dow),
                 _summary(device_id="phone-B", region="Mumbai",
                          spend=8000.0, income=9000.0)]
    history = [_report(1, acc=0.5, eps=1.0, gate=False),
               _report(2, acc=0.9, eps=2.0, gate=True)]
    rm = _round_metrics(accuracy_trend="improving", gate_pass_rate=0.5)

    payload = build_insights(summaries, history, _graph_features(), _distill(), rm)

    for key in INSIGHT_KEYS:
        assert key in payload, f"payload missing {key!r}"
    for field in FLEET_SUMMARY_FIELDS:
        assert field in payload["fleet_summary"], \
            f"fleet_summary missing {field!r}"

    fs = payload["fleet_summary"]
    assert fs["accuracy_trend"] == "improving"
    assert fs["gate_pass_rate"] == 0.5
    assert fs["peak_spend_hour"] == 14
    assert fs["peak_spend_day"] == "Sat"
    assert fs["top_category"] == "Rent"
    assert fs["budget_health"] == "healthy"
    assert abs(fs["savings_rate"] - 0.143) < 0.001  # (21000-18000)/21000

    assert payload["fleet"]["devices"] == 2
    assert len(payload["regions"]) == 2
    assert payload["federated"]["round_metrics"]["valid_rounds"] == 2


# --------------------------------------------------------------------------- #
# Test 2 — empty FL history never crashes
# --------------------------------------------------------------------------- #
def test_empty_fl_history():
    summaries = [_summary()]
    payload = build_insights(summaries, [], _graph_features(), _distill(),
                             _round_metrics(valid_rounds=0, total_rounds=0))

    assert payload["federated"]["rounds"] == []
    assert payload["federated"]["no_rounds"] is True
    assert payload["federated"]["final_accuracy"] == 0.0
    assert payload["model_package"]["round_completed"] == 0
    assert payload["fleet_summary"]["accuracy_trend"] == "stable"
    assert payload["federated_exchange"]["round"] == 0


# --------------------------------------------------------------------------- #
# Test 3 — a single device summary aggregates cleanly
# --------------------------------------------------------------------------- #
def test_single_device_summary():
    hour = [0.0] * 24
    hour[7] = 100.0
    payload = build_insights([_summary(hour=hour)], [_report(1, 0.8, 1.0, True)],
                             _graph_features(), _distill(), _round_metrics())

    assert payload["fleet"]["devices"] == 1
    assert len(payload["regions"]) == 1
    assert payload["regions"][0]["region"] == "Chennai"
    assert payload["regions"][0]["devices"] == 1
    peak = payload["fleet_summary"]["peak_spend_hour"]
    assert isinstance(peak, int) and 0 <= peak <= 23
    assert peak == 7


# --------------------------------------------------------------------------- #
# Test 4 — a short histogram is padded, never crashes
# --------------------------------------------------------------------------- #
def test_short_histogram_is_padded():
    summaries = [_summary(hour=[1.0] * 10)]
    payload = build_insights(summaries, [_report(1, 0.8, 1.0, True)],
                             _graph_features(), _distill(), _round_metrics())

    assert len(payload["time_of_day"]) == 24
    assert payload["time_of_day"][9]["amount"] == 1.0
    assert payload["time_of_day"][10]["amount"] == 0.0  # padded zeros
    assert payload["time_of_day"][23]["amount"] == 0.0


# --------------------------------------------------------------------------- #
# Test 5 — zero income means savings_rate 0.0, not a ZeroDivisionError
# --------------------------------------------------------------------------- #
def test_zero_income_savings_rate():
    summaries = [_summary(income=0.0)]
    payload = build_insights(summaries, [_report(1, 0.8, 1.0, True)],
                             _graph_features(), _distill(), _round_metrics())

    assert payload["fleet_summary"]["savings_rate"] == 0.0


def main():
    tests = [
        test_normal_build_insights,
        test_empty_fl_history,
        test_single_device_summary,
        test_short_histogram_is_padded,
        test_zero_income_savings_rate,
    ]
    for test in tests:
        test()
        print(f"PASS  {test.__name__}")
    print(f"\nAll {len(tests)} tests passed")


if __name__ == "__main__":
    main()