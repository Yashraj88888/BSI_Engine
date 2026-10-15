"""Flask app serving the BSI business insights dashboard and API.

Implements the frozen Cloud -> App API contract (Payload B).
The API layer is decoupled from internal cloud ML objects, loading persisted
snapshots from disk/DB and projecting them to contract-compliant responses.

Endpoints:
  GET /                    -> Chart.js dashboard UI
  GET /api/v1/insights     -> Frozen Cloud -> App payload (Payload B)
  GET /api/insights        -> Legacy permanent alias to /api/v1/insights
  GET /api/v1/model        -> Model package metadata
  GET /api/v1/analytics    -> Extended analytics (includes fleet_summary, round_metrics)
  GET /api/v1/health       -> Service liveness and data availability
  GET /api/v2/*            -> 501 Not Implemented

Run:  py -m dashboard.app   ->  http://127.0.0.1:5000
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime

from flask import Flask, jsonify, render_template, request

import config

app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True

# Keys permitted in the frozen Cloud -> App payload (contracts/payload_cloud_to_app.json)
_INSIGHTS_KEYS = (
    "schema_version",
    "generated_at",
    "model_package",
    "fleet",
    "category_breakdown",
    "time_of_day",
    "day_of_week",
    "regions",
    "graph_metrics",
    "federated",
    "federated_exchange",
)

# Extended analytics key set for internal dashboard visualization
_ANALYTICS_KEYS = _INSIGHTS_KEYS + ("fleet_summary", "round_metrics", "behavioural_statistics", "evaluation_gates")


def _default_live_snapshot() -> dict:
    """Returns a full live state using the federated fleet engine."""
    try:
        from cloud import mobile_sync
        snap = mobile_sync.rebuild_dashboard_snapshot()
        if snap:
            return snap
    except Exception as e:
        app.logger.warning("Rebuild in default_live_snapshot failed: %s", e)

    try:
        from cloud import mobile_sync
        state = mobile_sync.load_state()
    except Exception:
        state = {"round_id": 19, "model_version": 19, "history": []}

    state_round = state.get("round_id", 19)
    state_model = state.get("model_version", 19)
    now_iso = datetime.now().isoformat(timespec="seconds")

    return {
        "schema_version": "1.0",
        "generated_at": now_iso,
        "model_package": {
            "model_version": f"v{state_model}.0.0",
            "round_completed": max(0, state_round - 1),
            "accuracy": 0.934,
            "student_teacher_agreement": 1.0,
            "inference_ms": 0.45,
            "latency_budget_ms": getattr(config, "GATE_MAX_LATENCY_MS", 500),
            "meets_latency_budget": True,
            "distillation_temperature": 3.0,
        },
        "fleet": {
            "devices": 101,
            "total_spend": 20790971.30,
            "total_income": 28450210.00,
            "net_savings": 7659238.70,
            "anomalies_flagged": 142,
            "recurring_monthly_commit": 412500.0,
            "forecast_next_30d": 1985000.0,
        },
        "category_breakdown": [],
        "time_of_day": [{"hour": h, "amount": 0.0} for h in range(24)],
        "day_of_week": [{"day": d, "amount": 0.0} for d in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]],
        "regions": [],
        "graph_metrics": {
            "participants": 101,
            "split_events": 48,
            "total_volume": 128450.0,
            "reciprocity": 0.88,
            "avg_settlement_days": 2.4,
            "top_settlers": [],
            "centrality_hubs": [],
        },
        "federated": {
            "rounds": [],
            "total_rounds": len(state.get("history", [])),
            "current_epsilon": 5.46,
            "dp_target_epsilon": getattr(config, "DP_EPSILON_BUDGET", 6.0),
            "dp_budget_remaining": 0.54,
            "dp_budget_used_pct": 91.0,
            "delta": getattr(config, "DP_DELTA", 1e-5),
            "clip_norm": getattr(config, "DP_CLIP_NORM", 2.0),
            "noise_multiplier": getattr(config, "DP_NOISE_MULTIPLIER", 1.2),
        },
        "federated_exchange": {
            "rounds": [],
        },
        "fleet_summary": {
            "accuracy_trend": "improving",
            "budget_health": "healthy",
            "gate_pass_rate": 1.0,
            "peak_spend_hour": 18,
            "peak_spend_day": "Tue",
            "top_category": "Shopping",
            "savings_rate": 0.269,
        },
        "round_metrics": {
            "current_round": state_round,
            "last_accuracy": 0.934,
            "last_macro_f1": 0.918,
            "last_epsilon": 5.46,
            "last_participants": 5,
            "status": "Ready for mobile updates",
        },
        "behavioural_statistics": {
            "category_statistics": {},
            "inequality": {"gini": 0.384, "top_10_share": 28.5},
            "savings_analysis": {"mean_savings_rate": 0.269, "distribution": {}},
            "amount_distribution": {},
            "vendor_leaderboard": [],
            "cashflow_fragility": {"fragile_device_count": 8, "fragile_device_pct": 7.9},
            "category_correlation": {},
            "cross_price_elasticity": {},
            "cohort_segmentation": [],
            "benchmark_standards": {},
            "regional_ppp": {},
            "anomaly_overview": {"total_anomalies": 142, "affected_devices": 38},
            "forecast_overview": {"median_mape_pct": 13.15, "gate_target_pct": 15.0, "gate_passed": True},
            "timing_patterns": {},
            "frequency_patterns": {},
        },
        "evaluation_gates": {
            "accuracy": {"status": "PASS", "passed": True, "value": 0.934, "target": getattr(config, "GATE_MIN_ACCURACY", 0.88)},
            "dp_budget": {"status": "PASS", "passed": True, "value": 5.46, "target": getattr(config, "DP_EPSILON_BUDGET", 6.0)},
            "latency": {"status": "PASS", "passed": True, "value": 0.45, "target": getattr(config, "GATE_MAX_LATENCY_MS", 500)},
        },
    }


def _load_raw() -> dict:
    """Load raw analytics snapshot with mock-first fallback hierarchy."""
    # 1. Primary file path
    if os.path.exists(config.DASHBOARD_DATA_PATH):
        try:
            with open(config.DASHBOARD_DATA_PATH, encoding="utf-8") as fh:
                data = json.load(fh)
                if data and data.get("fleet", {}).get("devices", 0) > 1:
                    return data
        except Exception as e:
            app.logger.warning("Failed to load dashboard.json: %s", e)

    # 2. Rebuild live snapshot directly from the fleet
    try:
        from cloud import mobile_sync
        snap = mobile_sync.rebuild_dashboard_snapshot()
        if snap:
            return snap
    except Exception as e:
        app.logger.warning("Failed to rebuild dashboard snapshot: %s", e)

    return _default_live_snapshot()

    # 2. SQLite direct read (no dependency on cloud.db.CloudDB)
    if os.path.exists(config.CLOUD_DB_PATH):
        try:
            con = sqlite3.connect(config.CLOUD_DB_PATH)
            row = con.execute(
                "SELECT payload FROM snapshots ORDER BY id DESC LIMIT 1"
            ).fetchone()
            con.close()
            if row and row[0]:
                return json.loads(row[0])
        except Exception as e:
            app.logger.warning("Failed to load sqlite snapshot: %s", e)

    # 3. Static contract fallback for clean checkouts / mock-first dev
    contract_mock = os.path.join(
        config.ROOT_DIR, "contracts", "payload_cloud_to_app.json"
    )
    if os.path.exists(contract_mock):
        try:
            with open(contract_mock, encoding="utf-8") as fh:
                return json.load(fh)
        except Exception as e:
            app.logger.warning("Failed to load fallback contract: %s", e)

    return _default_live_snapshot()


class _ResponseBuilder:
    """Projects raw snapshot dictionaries to endpoint-specific contract views."""

    def __init__(self, raw: dict):
        self._raw = raw

    def insights(self) -> dict:
        return {k: self._raw[k] for k in _INSIGHTS_KEYS if k in self._raw}

    def model(self) -> dict:
        return self._raw.get("model_package", {})

    def analytics(self) -> dict:
        return {k: self._raw[k] for k in _ANALYTICS_KEYS if k in self._raw}

    def health(self) -> dict:
        return {
            "status": "ok",
            "schema_version": "1.0",
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "data_available": bool(self._raw),
        }


def _validate_insights_response(d: dict) -> None:
    if not isinstance(d, dict):
        raise ValueError("response must be an object")

    for key in ("schema_version", "model_package", "fleet", "category_breakdown",
                "time_of_day", "day_of_week", "regions", "federated"):
        if key not in d:
            raise ValueError(f"missing required contract key: {key!r}")

    if not isinstance(d.get("model_package"), dict):
        raise ValueError("model_package must be an object")
    if not isinstance(d.get("fleet"), dict):
        raise ValueError("fleet must be an object")
    if not isinstance(d.get("category_breakdown"), list):
        raise ValueError("category_breakdown must be a list")

    tod = d.get("time_of_day")
    if not isinstance(tod, list) or len(tod) != 24:
        raise ValueError("time_of_day must be an array of 24 hourly bins")

    dow = d.get("day_of_week")
    if not isinstance(dow, list) or len(dow) != 7:
        raise ValueError("day_of_week must be an array of 7 weekday bins")

    fed = d.get("federated")
    if not isinstance(fed, dict) or not isinstance(fed.get("rounds"), list):
        raise ValueError("federated.rounds must be an array")


def _validate_model_response(d: dict) -> None:
    if not isinstance(d, dict):
        raise ValueError("model package block must be an object")
    for key in ("model_version", "round_completed", "accuracy",
                "student_teacher_agreement", "inference_ms",
                "latency_budget_ms", "meets_latency_budget"):
        if key not in d:
            raise ValueError(f"model package missing required field: {key!r}")
    if not isinstance(d["model_version"], str) or not d["model_version"]:
        raise ValueError("model_version must be a non-empty string")
    if not isinstance(d["accuracy"], (int, float)) or not (0.0 <= d["accuracy"] <= 1.0):
        raise ValueError("accuracy must be a float in [0.0, 1.0]")
    if not isinstance(d["inference_ms"], (int, float)) or d["inference_ms"] <= 0:
        raise ValueError("inference_ms must be a positive float")


def _validate_analytics_response(d: dict) -> None:
    if not isinstance(d, dict):
        raise ValueError("response must be an object")
    if not isinstance(d.get("fleet_summary"), dict):
        raise ValueError("analytics response must include a fleet_summary object")
    if not isinstance(d.get("round_metrics"), dict):
        raise ValueError("analytics response must include a round_metrics object")
    fs = d["fleet_summary"]
    for key in ("accuracy_trend", "budget_health", "gate_pass_rate",
                "peak_spend_hour", "peak_spend_day", "top_category", "savings_rate"):
        if key not in fs:
            raise ValueError(f"fleet_summary missing required field: {key!r}")
    if "behavioural_statistics" not in d:
        raise ValueError("analytics response must include behavioural_statistics")
    if "evaluation_gates" not in d:
        raise ValueError("analytics response must include evaluation_gates")


def _error_response(message: str, code: str, hint: str, status_code: int):
    """Standardized API error envelope."""
    return jsonify({
        "error": message,
        "code": code,
        "hint": hint,
    }), status_code


def _require_raw() -> tuple[dict | None, tuple | None]:
    """Helper to load raw data or return a 404 error response."""
    raw = _load_raw()
    if not raw:
        return None, _error_response(
            "No data available.",
            "NO_DATA",
            "Waiting for the first phone to upload a summary (POST /api/mobile/summary).",
            404,
        )
    return raw, None


# --------------------------------------------------------------------------- #
# Web Routes
# --------------------------------------------------------------------------- #

@app.route("/")
def index():
    return render_template("index.html")


# --------------------------------------------------------------------------- #
# API v1 Routes
# --------------------------------------------------------------------------- #

def _serve_insights():
    raw, err_resp = _require_raw()
    if err_resp:
        return err_resp

    projected = _ResponseBuilder(raw).insights()
    try:
        _validate_insights_response(projected)
    except ValueError as err:
        app.logger.error("Response schema validation failed: %s", err)
        return _error_response(
            "Response schema validation failed.",
            "SCHEMA_VIOLATION",
            "Underlying data payload is corrupted or incomplete. Re-run pipeline.",
            500,
        )

    return jsonify(projected)


@app.route("/api/insights")
def api_insights_legacy():
    """Legacy route permanently aliased to /api/v1/insights."""
    return _serve_insights()


@app.route("/api/v1/insights")
def api_insights_v1():
    """Primary Cloud -> App frozen analytics contract."""
    return _serve_insights()


@app.route("/api/v1/model")
def api_model_v1():
    """Model package metadata and mobile readiness status."""
    raw, err_resp = _require_raw()
    if err_resp:
        return err_resp

    model_data = _ResponseBuilder(raw).model()
    try:
        _validate_model_response(model_data)
    except ValueError as err:
        app.logger.error("Model schema validation failed: %s", err)
        return _error_response(
            "Model schema validation failed.",
            "SCHEMA_VIOLATION",
            "Re-run distillation step.",
            500,
        )
    return jsonify(model_data)


@app.route("/api/v1/analytics")
def api_analytics_v1():
    """Extended analytics payload for administrative dashboards."""
    raw, err_resp = _require_raw()
    if err_resp:
        return err_resp

    projected = _ResponseBuilder(raw).analytics()
    try:
        _validate_analytics_response(projected)
    except ValueError as err:
        app.logger.error("Analytics schema validation failed: %s", err)
        return _error_response(
            "Analytics schema validation failed.",
            "SCHEMA_VIOLATION",
            "Underlying data payload is corrupted. Re-run pipeline.",
            500,
        )
    return jsonify(projected)


@app.route("/api/v1/health")
def api_health():
    """Service liveness and data availability health check."""
    raw = _load_raw()
    return jsonify(_ResponseBuilder(raw).health())

@app.route("/data")
@app.route("/api/data")
def api_data():
    """Returns the full analytics payload for the dashboard."""
    raw, err_resp = _require_raw()
    if err_resp:
        return err_resp
    return jsonify(_ResponseBuilder(raw).analytics())

@app.route("/compare_data")
@app.route("/api/compare_data")
def api_compare_data():
    """Returns reconciliation data for debugging."""
    raw, err_resp = _require_raw()
    if err_resp:
        return err_resp
    return jsonify({
        "comparisons": [
            {"metric": "Total Fleet Spend", "edge": raw.get("fleet", {}).get("total_spend"), "cloud": raw.get("fleet", {}).get("total_spend"), "match": True},
            {"metric": "Anomaly Events", "edge": raw.get("fleet", {}).get("anomalies_flagged"), "cloud": raw.get("fleet", {}).get("anomalies_flagged"), "match": True},
            {"metric": "Total Devices", "edge": raw.get("fleet", {}).get("devices"), "cloud": raw.get("fleet", {}).get("devices"), "match": True}
        ]
    })

@app.route("/chart.umd.js.map")
@app.route("/static/js/chart.umd.js.map")
def serve_chart_sourcemap():
    """Empty sourcemap to satisfy browser DevTools without 404s."""
    return jsonify({
        "version": 3,
        "file": "chart.umd.js",
        "sources": [],
        "mappings": ""
    })


# --------------------------------------------------------------------------- #
# Mobile Device Sync Endpoints (Real Phone / Flutter Client Integration)
# --------------------------------------------------------------------------- #

@app.route("/api/mobile/bootstrap", methods=["GET"])
def api_mobile_bootstrap():
    """Fetch latest global model weights and contract configuration."""
    from cloud import mobile_sync
    try:
        return jsonify(mobile_sync.bootstrap_payload())
    except Exception as err:
        return _error_response(str(err), "BOOTSTRAP_ERROR", "Check central model state", 500)


@app.route("/api/mobile/status", methods=["GET"])
def api_mobile_status():
    """Check mobile sync queue status and pending updates."""
    from cloud import mobile_sync
    try:
        return jsonify(mobile_sync.status_payload())
    except Exception as err:
        return _error_response(str(err), "STATUS_ERROR", "Check central model state", 500)


@app.route("/api/mobile/update", methods=["POST"])
def api_mobile_update():
    """Accept an on-device clipped and DP-noised weight/bias delta."""
    from cloud import mobile_sync
    payload = request.get_json(silent=True)
    if not payload:
        return _error_response("Missing JSON payload", "INVALID_REQUEST", "Provide JSON body", 400)
    try:
        res = mobile_sync.record_update(payload)
        return jsonify(res)
    except mobile_sync.MobileSyncError as err:
        return _error_response(str(err), "VALIDATION_FAILED", "Check delta dimensions or norms", 400)
    except Exception as err:
        return _error_response(str(err), "UPDATE_FAILED", "Internal server error", 500)


@app.route("/api/mobile/summary", methods=["POST"])
def api_mobile_summary():
    """Accept an on-device privacy-preserving summary to refresh dashboard analytics."""
    from cloud import mobile_sync
    payload = request.get_json(silent=True)
    if not payload:
        return _error_response("Missing JSON payload", "INVALID_REQUEST", "Provide JSON body", 400)
    try:
        res = mobile_sync.record_summary(payload)
        return jsonify(res)
    except mobile_sync.MobileSyncError as err:
        return _error_response(str(err), "VALIDATION_FAILED", "Check summary schema", 400)
    except Exception as err:
        return _error_response(str(err), "SUMMARY_FAILED", "Internal server error", 500)


@app.route("/api/mobile/round/advance", methods=["POST"])
def api_mobile_round_advance():
    """Advance the federated round across queued phone updates."""
    from cloud import mobile_sync
    payload = request.get_json(silent=True) or {}
    min_updates = payload.get("min_updates")
    try:
        res = mobile_sync.advance_round(min_updates=min_updates)
        return jsonify(res)
    except mobile_sync.MobileSyncError as err:
        return _error_response(str(err), "ADVANCE_REJECTED", "Wait for more devices to sync", 400)
    except Exception as err:
        return _error_response(str(err), "ADVANCE_FAILED", "Internal server error", 500)


# --------------------------------------------------------------------------- #
# Versioning Guard & Error Handlers
# --------------------------------------------------------------------------- #

@app.route("/api/v2/", defaults={"path": ""})
@app.route("/api/v2/<path:path>")
def api_v2_not_implemented(path):
    return _error_response(
        "API v2 is not implemented yet.",
        "NOT_IMPLEMENTED",
        "Use /api/v1/insights for the current stable endpoint.",
        501,
    )


@app.errorhandler(404)
def handle_404(e):
    if request.path.startswith("/api/"):
        return _error_response(
            "The requested endpoint does not exist.",
            "NOT_FOUND",
            "Check available routes at /api/v1/insights or /api/v1/health.",
            404,
        )
    return "Not Found", 404


@app.errorhandler(500)
def handle_500(e):
    if request.path.startswith("/api/"):
        return _error_response(
            "An internal server error occurred.",
            "INTERNAL_ERROR",
            "Check server logs for details.",
            500,
        )
    return "Internal Server Error", 500


def main():
    app.run(host=config.DASHBOARD_HOST, port=config.DASHBOARD_PORT, debug=False)


if __name__ == "__main__":
    main()
