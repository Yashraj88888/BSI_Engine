# -*- coding: utf-8 -*-
"""Dashboard API unit tests -- run with: py tests/test_api.py

Plain functions, uses Flask test_client. No live server or network needed.
Tests use mock.patch of dashboard.app._load_raw to isolate test states.
"""
from __future__ import annotations

import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import dashboard.app as app_module
from dashboard.app import app, _INSIGHTS_KEYS

# Sample contract-compliant payload
def _sample_payload() -> dict:
    return {
        "schema_version": "1.0",
        "model_version": "v1.0.0",
        "session_id": "sim-20260820-100000",
        "generated_at": "2026-08-20T10:00:00",
        "model_package": {
            "model_version": "v1.0.0",
            "round_completed": 18,
            "accuracy": 0.8959,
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
        "day_of_week": [{"day": d, "amount": 0.0} for d in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")],
        "regions": [{
            "region": "Bengaluru", "devices": 27, "spend": 6080026.14,
            "income": 7104999.54, "top_category": "Rent", "avg_spend_per_device": 225186.15,
        }],
        "graph_metrics": {
            "participants": 100, "split_events": 398, "total_volume": 601001.32,
            "reciprocity": 0.041, "avg_settlement_days": 60.0,
            "top_settlers": [{"device": "a8e3f1b2", "settled_amount": 13016.06}],
            "unsettled_ratio": 0.959,
            "group_split": {"n_groups": 12, "avg_group_size": 4.1, "largest_group_size": 8, "multi_payer_ratio": 0.667, "intra_group_reciprocity": 0.38}
        },
        "federated": {
            "rounds": [{"round": 18, "participants": 20, "accuracy": 0.8959, "epsilon": 6.007, "gate_passed": True, "regions": {"Pune": 4}}],
            "final_accuracy": 0.8959,
            "accuracy_target": 0.88,
            "cumulative_epsilon": 6.007,
            "delta": 0.00001,
            "secure_aggregation": True,
            "noise_multiplier": 1.2,
        },
        "federated_exchange": {
            "round": 18,
            "participants": [{
                "device": "dev-038", "region": "Pune", "local_examples": 177,
                "params_sent": 1584, "weight_delta_l2": 1.6483, "bias_delta_l2": 0.6254, "update_l2": 1.7629,
            }],
        },
        # Internal fields that should NOT leak into /api/v1/insights
        "round_metrics": {"gate_pass_rate": 0.8, "accuracy_trend": "improving"},
        "fleet_summary": {
            "accuracy_trend": "improving",
            "budget_health": "exhausted",
            "gate_pass_rate": 0.8,
            "peak_spend_hour": 14,
            "peak_spend_day": "Fri",
            "top_category": "Rent",
            "savings_rate": 0.15,
        },
        "behavioural_statistics": {
            "gini_coefficient": 0.42,
            "merchant_hhi": {"overall": 1200},
            "salary_day_effect": {"salary_week_ratio": 1.45},
            "cross_price_elasticity": {},
            "behavioural_cohorts": [],
        },
        "evaluation_gates": {
            "accuracy": {"val": 0.8959, "threshold": 0.88, "passed": True},
            "macro_f1": {"val": 0.87, "threshold": 0.80, "passed": True},
            "distilled_latency_ms": {"val": 0.011, "threshold": 500, "passed": True},
        },
        "model_package_data": {"W": [], "b": []},
    }


def test_health_returns_200():
    client = app.test_client()
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["schema_version"] == "1.0"
    assert "timestamp" in data
    assert "data_available" in data


def test_insights_with_mock_data():
    client = app.test_client()
    with mock.patch("dashboard.app._load_raw", side_effect=_sample_payload):
        resp = client.get("/api/v1/insights")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["schema_version"] == "1.0"
        for key in _INSIGHTS_KEYS:
            assert key in data, f"missing contract key: {key}"
        assert len(data["time_of_day"]) == 24
        assert len(data["day_of_week"]) == 7


def test_insights_no_internal_keys():
    client = app.test_client()
    with mock.patch("dashboard.app._load_raw", side_effect=_sample_payload):
        resp = client.get("/api/v1/insights")
        assert resp.status_code == 200
        data = resp.get_json()
        forbidden_keys = {"session_id", "round_metrics", "model_package_data", "fleet_summary", "model_version"}
        found_forbidden = forbidden_keys.intersection(set(data.keys()))
        assert not found_forbidden, f"internal keys leaked in /api/v1/insights: {found_forbidden}"


def test_insights_no_data_returns_404():
    client = app.test_client()
    with mock.patch("dashboard.app._load_raw", side_effect=lambda: {}):
        resp = client.get("/api/v1/insights")
        assert resp.status_code == 404
        data = resp.get_json()
        assert data["code"] == "NO_DATA"
        assert "error" in data
        assert "hint" in data


def test_insights_corrupt_data_returns_500():
    client = app.test_client()
    with mock.patch("dashboard.app._load_raw", side_effect=lambda: {"schema_version": "1.0"}):
        resp = client.get("/api/v1/insights")
        assert resp.status_code == 500
        data = resp.get_json()
        assert data["code"] == "SCHEMA_VIOLATION"
        assert "error" in data


def test_model_endpoint():
    client = app.test_client()
    with mock.patch("dashboard.app._load_raw", side_effect=_sample_payload):
        resp = client.get("/api/v1/model")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["model_version"] == "v1.0.0"
        assert data["round_completed"] == 18
        assert data["meets_latency_budget"] is True
        assert "fleet" not in data


def test_analytics_endpoint():
    client = app.test_client()
    with mock.patch("dashboard.app._load_raw", side_effect=_sample_payload):
        resp = client.get("/api/v1/analytics")
        assert resp.status_code == 200
        data = resp.get_json()
        assert "fleet_summary" in data
        assert "round_metrics" in data
        assert data["fleet_summary"]["top_category"] == "Rent"


def test_v2_returns_501():
    client = app.test_client()
    resp = client.get("/api/v2/insights")
    assert resp.status_code == 501
    data = resp.get_json()
    assert data["code"] == "NOT_IMPLEMENTED"
    assert "v2 is not implemented" in data["error"]


def test_legacy_route_works():
    client = app.test_client()
    with mock.patch("dashboard.app._load_raw", side_effect=_sample_payload):
        resp = client.get("/api/insights")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["schema_version"] == "1.0"
        assert "category_breakdown" in data


def test_analytics_no_data_returns_404():
    client = app.test_client()
    with mock.patch("dashboard.app._load_raw", side_effect=lambda: {}):
        resp = client.get("/api/v1/analytics")
        assert resp.status_code == 404
        data = resp.get_json()
        assert data["code"] == "NO_DATA"


def test_insights_wrong_length_time_of_day_returns_500():
    client = app.test_client()
    def bad_payload():
        p = _sample_payload()
        p["time_of_day"] = p["time_of_day"][:23]
        return p
    with mock.patch("dashboard.app._load_raw", side_effect=bad_payload):
        resp = client.get("/api/v1/insights")
        assert resp.status_code == 500
        data = resp.get_json()
        assert data["code"] == "SCHEMA_VIOLATION"


def main():
    tests = [
        test_health_returns_200,
        test_insights_with_mock_data,
        test_insights_no_internal_keys,
        test_insights_no_data_returns_404,
        test_insights_corrupt_data_returns_500,
        test_model_endpoint,
        test_analytics_endpoint,
        test_v2_returns_501,
        test_legacy_route_works,
        test_analytics_no_data_returns_404,
        test_insights_wrong_length_time_of_day_returns_500,
    ]
    for t in tests:
        t()
        print(f"PASS  {t.__name__}")
    print(f"\nAll {len(tests)} API tests passed")


if __name__ == "__main__":
    main()
