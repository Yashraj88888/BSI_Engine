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

import numpy as np
from flask import Flask, jsonify, render_template, request

import config
from cloud import mobile_sync
from edge.device import EdgeDevice
from federated.client import FLClient

app = Flask(__name__)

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
_ANALYTICS_KEYS = _INSIGHTS_KEYS + ("fleet_summary", "round_metrics")


def _load_raw() -> dict:
    """Load raw analytics snapshot with mock-first fallback hierarchy."""
    # 1. Primary file path
    if os.path.exists(config.DASHBOARD_DATA_PATH):
        try:
            with open(config.DASHBOARD_DATA_PATH, encoding="utf-8") as fh:
                data = json.load(fh)
                if data:
                    return data
        except Exception as e:
            app.logger.warning("Failed to load dashboard.json: %s", e)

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

    return {}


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
            "Run `py simulate.py` or generate mock data first.",
            404,
        )
    return raw, None


# --------------------------------------------------------------------------- #
# Web Routes
# --------------------------------------------------------------------------- #

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/mobile")
def mobile():
    """Development mobile-client simulator for JSON and SMS-shaped input."""
    return render_template("mobile.html")


def _mobile_json():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise mobile_sync.MobileSyncError("request body must be a JSON object")
    return payload


@app.errorhandler(mobile_sync.MobileSyncError)
def handle_mobile_error(error):
    if request.path.startswith("/api/mobile/"):
        return _error_response(str(error), "INVALID_MOBILE_REQUEST", "Check the mobile handoff contract.", 400)
    return handle_500(error)


@app.route("/api/mobile/bootstrap")
def mobile_bootstrap():
    return jsonify(mobile_sync.bootstrap_payload())


@app.route("/api/mobile/status")
def mobile_status():
    return jsonify(mobile_sync.status_payload())


@app.route("/api/mobile/update", methods=["POST"])
def mobile_update():
    return jsonify(mobile_sync.record_update(_mobile_json()))


@app.route("/api/mobile/summary", methods=["POST"])
def mobile_summary():
    return jsonify(mobile_sync.record_summary(_mobile_json()))


@app.route("/api/mobile/round/advance", methods=["POST"])
def mobile_advance():
    payload = request.get_json(silent=True) or {}
    return jsonify(mobile_sync.advance_round(payload.get("min_updates")))


@app.route("/api/mobile/local-preview", methods=["POST"])
def mobile_local_preview():
    """Run the reference edge path and return only UI-safe results."""
    payload = _mobile_json()
    records = payload.get("records")
    if not isinstance(records, list) or not records:
        raise mobile_sync.MobileSyncError("records must be a non-empty array")

    device_id = str(payload.get("device_id", "browser-phone"))
    region = str(payload.get("region", "Bengaluru"))
    device = EdgeDevice(device_id, region)
    device.ingest_json(records)
    insights = device.local_insights()
    summary = mobile_sync.asdict(device.cloud_summary())

    bootstrap = mobile_sync.bootstrap_payload()
    X, y = device.training_tensors()
    split = max(1, int(len(y) * 0.2)) if len(y) > 1 else 0
    client = FLClient(device_id, X[split:], y[split:], X[:split], y[:split])
    global_flat = np.asarray(bootstrap["global_flat"], dtype=float)
    delta, n_examples = client.local_update(
        global_flat, round_seed=config.RANDOM_SEED, n_participants=1
    )
    return jsonify({
        "device_id": device_id,
        "region": region,
        "summary": summary,
        "update": {
            "round_id": bootstrap["round_id"],
            "model_version": bootstrap["model_version"],
            "n_examples": n_examples,
            "feature_dim": bootstrap["config"]["feature_dim"],
            "n_classes": bootstrap["config"]["n_classes"],
            "params_len": bootstrap["config"]["params_len"],
            "delta_flat": delta.tolist(),
            "clip_norm": bootstrap["config"]["dp_clip_norm"],
            "noise_multiplier": bootstrap["config"]["dp_noise_multiplier"],
            "dp_mode": bootstrap["config"]["dp_mode"],
            "eval_examples": client.n_val,
            "confusion_matrix": client.evaluate(global_flat)[2].tolist(),
        },
        "insights": mobile_sync.asdict(insights),
        "diagnostics": {
            "training_examples": n_examples,
            "validation_examples": client.n_val,
            "delta_norm": float(np.linalg.norm(delta)),
            "round_id": bootstrap["round_id"],
            "model_version": bootstrap["model_version"],
        },
    })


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
