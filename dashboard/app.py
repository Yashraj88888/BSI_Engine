"""Flask app serving the BSI business insights dashboard.

Reads the aggregated, privacy-safe snapshot produced by the cloud aggregator
(artifacts/dashboard.json or the cloud DB) and serves it to a Chart.js frontend.
The dashboard only ever shows *aggregated* population-level insights — never an
individual user's raw transactions (Pipeline.pdf: "aggregated, privacy-safe
trend dashboard ... never individual-level data").

Run:  py -m dashboard.app   ->  http://127.0.0.1:5000
"""
from __future__ import annotations

import json
import os

from flask import Flask, jsonify, render_template

import config
from cloud.db import CloudDB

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


@app.route("/")
def index():
    return render_template("index.html")


def _serve_payload():
    payload = _load_payload()
    if not payload:
        return jsonify({"error": "No insights yet. Run `py simulate.py` first."}), 404
    return jsonify(payload)


@app.route("/api/insights")
def api_insights():
    return _serve_payload()


@app.route("/api/v1/insights")
def api_insights_v1():
    return _serve_payload()


@app.route("/api/v1/health")
def api_health():
    return jsonify({"status": "ok"})


def main():
    app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()
