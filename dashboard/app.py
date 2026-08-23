"""Flask app serving the BSI business insights dashboard.

Reads the aggregated, privacy-safe snapshot produced by the cloud aggregator
(artifacts/dashboard.json or the cloud DB) and serves it to a Chart.js frontend.
The dashboard only ever shows *aggregated* population-level insights — never an
individual user's raw transactions (Pipeline.pdf: "aggregated, privacy-safe
trend dashboard ... never individual-level data").

Run:  py -m dashboard.app   ->  http://127.0.0.1:5050
(port configurable via the BSI_DASHBOARD_PORT env var / config.DASHBOARD_PORT)
"""
from __future__ import annotations

import json
import os

from flask import Flask, jsonify, render_template, request

import config
from cloud.db import CloudDB
from cloud.mobile_sync import (
    MobileSyncError,
    advance_round,
    bootstrap_payload,
    record_summary,
    record_update,
    status_payload,
)

app = Flask(__name__)


def _load_payload() -> dict:
    if os.path.exists(config.DASHBOARD_DATA_PATH):
        with open(config.DASHBOARD_DATA_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    try:
        db = CloudDB()
        snap = db.latest_snapshot()
        db.close()
        if snap:
            return snap
    except Exception:  # noqa: BLE001 - dashboard should still render
        pass
    return {}


def _load_comparison() -> dict:
    if os.path.exists(config.COMPARISON_DATA_PATH):
        with open(config.COMPARISON_DATA_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    return {}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/compare")
def compare():
    return render_template("compare.html")


@app.route("/analytics")
def analytics():
    return render_template("analytics.html")


@app.route("/api/insights")
def api_insights():
    payload = _load_payload()
    if not payload:
        return jsonify({"error": "No insights yet. Run `py simulate.py` first."}), 404
    return jsonify(payload)


@app.route("/api/comparison")
def api_comparison():
    payload = _load_comparison()
    if not payload:
        return jsonify({"error": "No comparison data yet. Run `py simulate.py` first."}), 404
    return jsonify(payload)


@app.route("/api/mobile/bootstrap")
def api_mobile_bootstrap():
    return jsonify(bootstrap_payload())


@app.route("/api/mobile/status")
def api_mobile_status():
    return jsonify(status_payload())


@app.route("/api/mobile/update", methods=["POST"])
def api_mobile_update():
    try:
        return jsonify(record_update(request.get_json(force=True)))
    except MobileSyncError as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/api/mobile/summary", methods=["POST"])
def api_mobile_summary():
    try:
        return jsonify(record_summary(request.get_json(force=True)))
    except MobileSyncError as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/api/mobile/round/advance", methods=["POST"])
def api_mobile_advance_round():
    body = request.get_json(silent=True) or {}
    try:
        return jsonify(advance_round(body.get("min_updates")))
    except MobileSyncError as exc:
        return jsonify({"error": str(exc)}), 400



def main():
    app.run(host=config.DASHBOARD_HOST, port=config.DASHBOARD_PORT, debug=False)


if __name__ == "__main__":
    main()
