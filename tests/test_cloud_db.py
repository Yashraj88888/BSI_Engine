"""Cloud DB unit tests — run with: py tests/test_cloud_db.py

Plain functions, no test framework. Each test uses its own in-memory DB so
artifacts/cloud.db is never touched.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cloud.db import CloudDB, REQUIRED_KEYS  # noqa: E402


def _payload(session_id: str = "sim-20260817-120500",
             model_version: str = "v1.0.0", round_completed: int = 18,
             accuracy: float = 0.8959, epsilon: float = 6.007) -> dict:
    """A minimal but valid snapshot payload matching the locked schema."""
    return {
        "schema_version": "1.0",
        "model_version": model_version,
        "generated_at": "2026-08-17T12:05:00",
        "session_id": session_id,
        "model_package": {
            "model_version": model_version,
            "round_completed": round_completed,
            "accuracy": accuracy,
            "student_teacher_agreement": 0.8293,
            "inference_ms": 0.011,
            "latency_budget_ms": 500,
            "meets_latency_budget": True,
            "distillation_temperature": 3.0,
        },
        "fleet": {
            "devices": 100,
            "total_spend": 22270536.62,
            "total_income": 26156479.13,
            "net_savings": 3885942.51,
            "anomalies_flagged": 452,
            "recurring_monthly_commit": 2345382.45,
            "forecast_next_30d": 15262970.58,
        },
        "category_breakdown": [{"category": "Food", "amount": 1495478.27}],
        "time_of_day": [{"hour": h, "amount": 0.0} for h in range(24)],
        "day_of_week": [{"day": d, "amount": 0.0}
                        for d in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")],
        "regions": [{
            "region": "Bengaluru", "devices": 27, "spend": 6080026.14,
            "income": 7104999.54, "top_category": "Rent",
            "avg_spend_per_device": 225186.15,
        }],
        "graph_metrics": {
            "participants": 100, "split_events": 398, "total_volume": 601001.32,
            "reciprocity": 0.041, "avg_settlement_days": 60.0,
            "top_settlers": [{"device": "dev-082", "settled_amount": 13016.06}],
            "unsettled_ratio": 0.959,
        },
        "federated": {
            "rounds": [
                {"round": 1, "participants": 20, "accuracy": 0.4206,
                 "epsilon": 2.564, "gate_passed": False,
                 "regions": {"Bengaluru": 4, "Mumbai": 4}},
                {"round": round_completed, "participants": 20,
                 "accuracy": accuracy, "epsilon": epsilon, "gate_passed": True,
                 "regions": {"Bengaluru": 4, "Mumbai": 4}},
            ],
            "final_accuracy": accuracy,
            "accuracy_target": 0.88,
            "cumulative_epsilon": epsilon,
            "delta": 0.00001,
            "secure_aggregation": True,
            "noise_multiplier": 1.2,
        },
        "federated_exchange": {
            "round": round_completed,
            "participants": [{
                "device": "dev-038", "region": "Pune", "local_examples": 177,
                "params_sent": 1584, "weight_delta_l2": 1.6483,
                "bias_delta_l2": 0.6254, "update_l2": 1.7629,
            }],
        },
    }


# --------------------------------------------------------------------------- #
# Test 1 — a valid snapshot saves and loads back correctly
# --------------------------------------------------------------------------- #
def test_valid_snapshot_saves_and_loads():
    db = CloudDB(path=":memory:")
    snap_id = db.save_snapshot(_payload(
        session_id="sim-20260817-120500", model_version="v1.0.0"))
    assert isinstance(snap_id, int) and snap_id > 0

    back = db.latest_snapshot()
    assert back is not None
    for key in REQUIRED_KEYS:
        assert key in back, f"loaded snapshot missing {key!r}"
    assert back["model_version"] == "v1.0.0"
    assert back["session_id"] == "sim-20260817-120500"
    db.close()


# --------------------------------------------------------------------------- #
# Test 2 — an invalid snapshot is rejected and nothing is written
# --------------------------------------------------------------------------- #
def test_invalid_snapshot_is_rejected():
    db = CloudDB(path=":memory:")
    bad = _payload()
    del bad["time_of_day"]

    raised = False
    try:
        db.save_snapshot(bad)
    except ValueError as exc:
        raised = True
        assert "time_of_day" in str(exc), f"unexpected message: {exc}"
    assert raised, "expected ValueError for a snapshot missing time_of_day"
    assert db.list_snapshots() == [], "rejected snapshot must not be stored"
    db.close()


# --------------------------------------------------------------------------- #
# Test 3 — multiple rounds accumulate correctly
# --------------------------------------------------------------------------- #
def test_multiple_rounds_accumulate():
    db = CloudDB(path=":memory:")
    for session, rnd in (("sim-A", 6), ("sim-B", 12), ("sim-C", 18)):
        db.save_snapshot(_payload(session_id=session, round_completed=rnd))

    rows = db.list_snapshots()
    assert len(rows) == 3, f"expected 3 rows, got {len(rows)}"
    assert rows[0]["round_completed"] == 18, "newest snapshot must come first"

    latest = db.latest_snapshot()
    assert latest["model_package"]["round_completed"] == 18

    for session, rnd in (("sim-A", 6), ("sim-B", 12), ("sim-C", 18)):
        snap = db.get_snapshot(session)
        assert snap is not None, f"snapshot {session} not found"
        assert snap["model_package"]["round_completed"] == rnd
    assert db.get_snapshot("sim-does-not-exist") is None
    db.close()


# --------------------------------------------------------------------------- #
# Test 4 — multiple model versions are tracked in the ledger
# --------------------------------------------------------------------------- #
def test_multiple_model_versions_are_tracked():
    db = CloudDB(path=":memory:")
    for i, (session, ver) in enumerate((
            ("sim-1", "v1.0.0"), ("sim-2", "v1.0.0"), ("sim-3", "v1.1.0"))):
        db.save_snapshot(_payload(session_id=session, model_version=ver,
                                 round_completed=6 + i * 6))

    rows = db.list_model_versions()
    assert len(rows) == 3, f"expected 3 ledger rows, got {len(rows)}"
    assert sum(1 for r in rows if r["model_version"] == "v1.0.0") == 2
    assert sum(1 for r in rows if r["model_version"] == "v1.1.0") == 1
    assert all(r["snapshot_id"] is not None for r in rows)
    db.close()


# --------------------------------------------------------------------------- #
# Test 5 — the stored JSON blob is deterministic
# --------------------------------------------------------------------------- #
def test_deterministic_json_blob():
    db = CloudDB(path=":memory:")
    base = _payload(round_completed=18)
    db.save_snapshot({**base, "session_id": "sim-A"})
    db.save_snapshot({**base, "session_id": "sim-B"})

    b1 = db.get_snapshot("sim-A")
    b2 = db.get_snapshot("sim-B")
    assert b1 is not None and b2 is not None
    del b1["session_id"]
    del b2["session_id"]
    assert json.dumps(b1, sort_keys=True) == json.dumps(b2, sort_keys=True), \
        "identical payloads must produce identical blobs (apart from session_id)"
    db.close()


def main():
    tests = [
        test_valid_snapshot_saves_and_loads,
        test_invalid_snapshot_is_rejected,
        test_multiple_rounds_accumulate,
        test_multiple_model_versions_are_tracked,
        test_deterministic_json_blob,
    ]
    for test in tests:
        test()
        print(f"PASS  {test.__name__}")
    print(f"\nAll {len(tests)} tests passed")


if __name__ == "__main__":
    main()
