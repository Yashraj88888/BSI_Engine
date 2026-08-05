"""Cloud database — persistence for aggregated insights + user-uploaded data.

Pipeline.pdf Stage 2: "Store Data extracted from OCR in the cloud DB." Here we
persist the aggregated dashboard snapshot, the privacy-safe per-region rollups
and the group-split edge list. Individual raw transactions are never stored —
only aggregates and user-uploaded split events.
"""
from __future__ import annotations

import json
import sqlite3

import config


class CloudDB:
    def __init__(self, path: str = config.CLOUD_DB_PATH):
        self.path = path
        self._conn = sqlite3.connect(path)
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                generated_at TEXT,
                payload TEXT
            );
            CREATE TABLE IF NOT EXISTS split_events (
                device_id TEXT, peer TEXT, amount REAL, ts TEXT
            );
            """
        )
        self._conn.commit()

    def save_snapshot(self, payload: dict) -> None:
        self._conn.execute(
            "INSERT INTO snapshots (generated_at, payload) VALUES (?, ?)",
            (payload.get("generated_at"), json.dumps(payload)),
        )
        self._conn.commit()

    def latest_snapshot(self) -> dict | None:
        row = self._conn.execute(
            "SELECT payload FROM snapshots ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return json.loads(row[0]) if row else None

    def save_split_events(self, events: list[dict]) -> None:
        self._conn.executemany(
            "INSERT INTO split_events (device_id, peer, amount, ts) "
            "VALUES (:device_id, :peer, :amount, :ts)", events,
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()
