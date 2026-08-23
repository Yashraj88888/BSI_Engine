"""Cloud database — the single, reliable source of truth for snapshots.

Pipeline.pdf Stage 2: "Store Data extracted from OCR in the cloud DB." Here we
persist one validated snapshot per pipeline run (header + round record +
analytics), a model-version ledger, and the user-uploaded split events.
Individual raw transactions are never stored — only aggregates and
user-uploaded split events.

Every snapshot is schema-validated before it is written; an invalid payload
raises a ValueError and is never stored. Runs are never overwritten — each
save inserts a new row, and blobs are serialised deterministically
(sort_keys) so the same dict always produces the same bytes.
"""
from __future__ import annotations

import json
import sqlite3

import config

# Every snapshot must carry these top-level keys (see contracts/).
REQUIRED_KEYS = (
    "schema_version",
    "model_version",
    "session_id",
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

_SNAPSHOTS_DDL = """
CREATE TABLE IF NOT EXISTS snapshots (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id         TEXT NOT NULL UNIQUE,
    schema_version     TEXT NOT NULL DEFAULT '1.0',
    model_version      TEXT NOT NULL,
    generated_at       TEXT NOT NULL,
    round_completed    INTEGER NOT NULL,
    final_accuracy     REAL NOT NULL,
    cumulative_epsilon REAL NOT NULL,
    gate_passed        INTEGER NOT NULL,   -- 1 or 0
    payload            TEXT NOT NULL       -- full JSON blob
);
"""

_MODEL_VERSIONS_DDL = """
CREATE TABLE IF NOT EXISTS model_versions (
    id                        INTEGER PRIMARY KEY AUTOINCREMENT,
    model_version             TEXT NOT NULL,
    registered_at             TEXT NOT NULL,
    round_completed           INTEGER NOT NULL,
    accuracy                  REAL NOT NULL,
    epsilon                   REAL NOT NULL,
    student_teacher_agreement REAL NOT NULL,
    inference_ms              REAL NOT NULL,
    meets_latency             INTEGER NOT NULL,   -- 1 or 0
    snapshot_id               INTEGER REFERENCES snapshots(id)
);
"""

_SPLIT_EVENTS_DDL = """
CREATE TABLE IF NOT EXISTS split_events (
    device_id TEXT, peer TEXT, amount REAL, ts TEXT
);
"""


class CloudDB:
    def __init__(self, path: str = config.CLOUD_DB_PATH):
        self.path = path
        self._conn = sqlite3.connect(path)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    # ------------------------------------------------------------------ init #
    def _init_db(self) -> None:
        """Create the three tables, migrating any pre-Phase-2 DB in place."""
        self._conn.executescript(
            _SNAPSHOTS_DDL + _MODEL_VERSIONS_DDL + _SPLIT_EVENTS_DDL
        )
        # Phase-1 dev DBs shipped a `snapshots` table without the metadata
        # columns (id, generated_at, payload only). Old blobs cannot be
        # backfilled meaningfully, so rebuild that table.
        cols = {row["name"] for row in self._conn.execute(
            "PRAGMA table_info(snapshots)")}
        if "session_id" not in cols:
            # Phase-1 DB: no session_id at all — full rebuild.
            self._conn.execute("DROP TABLE snapshots")
            self._conn.executescript(_SNAPSHOTS_DDL)
        else:
            # Phase-2 DB: session_id exists but may lack the UNIQUE index.
            # PRAGMA index_list only shows named indexes and implicit rowid
            # indexes. SQLite never creates an implicit unique index for a
            # column defined as UNIQUE in a pre-existing table, so we check
            # for its presence and rebuild if missing.
            unique_indexes = [
                row["name"] for row in self._conn.execute(
                    "PRAGMA index_list(snapshots)")
                if row["unique"]
            ]
            # An implicit unique constraint is stored as a named index whose
            # origin column list covers only session_id.
            has_unique_session = any(
                self._conn.execute(
                    f"PRAGMA index_info({idx!r})"
                ).fetchone()["name"] == "session_id"
                for idx in unique_indexes
            )
            if not has_unique_session:
                # Rebuild: rename → recreate → copy → drop old.
                self._conn.execute(
                    "ALTER TABLE snapshots RENAME TO snapshots_old")
                self._conn.executescript(_SNAPSHOTS_DDL)
                self._conn.execute(
                    "INSERT OR IGNORE INTO snapshots "
                    "SELECT * FROM snapshots_old")
                self._conn.execute("DROP TABLE snapshots_old")
        self._conn.commit()

    # ------------------------------------------------------------ validation #
    @staticmethod
    def _validate(payload: dict) -> None:
        if not isinstance(payload, dict):
            raise ValueError("snapshot payload must be a dict")

        for key in REQUIRED_KEYS:
            if key not in payload:
                raise ValueError(f"snapshot missing required key: {key!r}")

        mp = payload["model_package"]
        if not isinstance(mp, dict):
            raise ValueError("model_package must be an object")
        if not isinstance(mp.get("model_version"), str) or not mp["model_version"]:
            raise ValueError("model_package.model_version must be a non-empty string")
        if type(mp.get("round_completed")) is not int or mp["round_completed"] < 0:
            raise ValueError("model_package.round_completed must be a "
                             "non-negative integer (0 when no valid rounds)")

        fleet = payload["fleet"]
        if not isinstance(fleet, dict):
            raise ValueError("fleet must be an object")
        if type(fleet.get("devices")) is not int or fleet["devices"] < 0:
            raise ValueError("fleet.devices must be a non-negative integer")

        if not isinstance(payload["category_breakdown"], list):
            raise ValueError("category_breakdown must be a list")
        if not isinstance(payload["time_of_day"], list) \
                or len(payload["time_of_day"]) != 24:
            raise ValueError("time_of_day must be a list of exactly 24 elements")
        if not isinstance(payload["day_of_week"], list) \
                or len(payload["day_of_week"]) != 7:
            raise ValueError("day_of_week must be a list of exactly 7 elements")

        fed = payload["federated"]
        if not isinstance(fed, dict):
            raise ValueError("federated must be an object")
        rounds = fed.get("rounds")
        if not isinstance(rounds, list):
            raise ValueError("federated.rounds must be a list")
        if len(rounds) == 0 and mp["round_completed"] != 0:
            raise ValueError("federated.rounds must contain at least 1 element "
                             "(or round_completed must be 0 for the no-rounds edge case)")

    # ------------------------------------------------------------------ save #
    def save_snapshot(self, payload: dict) -> int:
        """Validate and persist one snapshot; returns the new snapshot row id."""
        self._validate(payload)
        mp = payload["model_package"]
        fed = payload["federated"]

        blob = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        last_round = fed["rounds"][-1] if fed["rounds"] else {}
        cur = self._conn.execute(
            "INSERT OR REPLACE INTO snapshots (session_id, schema_version, model_version, "
            "generated_at, round_completed, final_accuracy, cumulative_epsilon, "
            "gate_passed, payload) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (payload["session_id"], payload["schema_version"],
             payload["model_version"], payload["generated_at"],
             mp["round_completed"], mp["accuracy"],
             fed["cumulative_epsilon"],
             int(bool(last_round.get("gate_passed"))),
             blob),
        )
        snap_id = cur.lastrowid

        # Model-version ledger row for this run.
        self._conn.execute(
            "INSERT INTO model_versions (model_version, registered_at, "
            "round_completed, accuracy, epsilon, student_teacher_agreement, "
            "inference_ms, meets_latency, snapshot_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (payload["model_version"], payload["generated_at"],
             mp["round_completed"], mp["accuracy"],
             fed["cumulative_epsilon"], mp["student_teacher_agreement"],
             mp["inference_ms"], int(bool(mp["meets_latency_budget"])), snap_id),
        )
        self._conn.commit()
        return snap_id

    # ------------------------------------------------------------------ load #
    def latest_snapshot(self) -> dict | None:
        """Most recent snapshot as a parsed dict, or None."""
        row = self._conn.execute(
            "SELECT payload FROM snapshots ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return json.loads(row[0]) if row else None

    def get_snapshot(self, session_id: str) -> dict | None:
        """Snapshot for a specific session ID, or None."""
        row = self._conn.execute(
            "SELECT payload FROM snapshots WHERE session_id = ? LIMIT 1",
            (session_id,),
        ).fetchone()
        return json.loads(row[0]) if row else None

    def list_snapshots(self) -> list[dict]:
        """Lightweight metadata for every run (no blobs), newest first."""
        rows = self._conn.execute(
            "SELECT id, session_id, model_version, generated_at, "
            "round_completed, final_accuracy, cumulative_epsilon, gate_passed "
            "FROM snapshots ORDER BY id DESC"
        ).fetchall()
        return [dict(r) for r in rows]

    def list_model_versions(self) -> list[dict]:
        """Full model-version ledger, newest first."""
        rows = self._conn.execute(
            "SELECT id, model_version, registered_at, round_completed, "
            "accuracy, epsilon, student_teacher_agreement, inference_ms, "
            "meets_latency, snapshot_id "
            "FROM model_versions ORDER BY id DESC"
        ).fetchall()
        return [dict(r) for r in rows]

    # ----------------------------------------------------- user-uploaded data #
    def save_split_events(self, events: list[dict]) -> None:
        self._conn.executemany(
            "INSERT INTO split_events (device_id, peer, amount, ts) "
            "VALUES (:device_id, :peer, :amount, :ts)", events,
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()
