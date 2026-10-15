"""Encrypted on-device transaction store (SQLCipher emulation).

Technologies.pdf choice: SQLCipher for transparent encryption at rest. SQLCipher
needs a native build, so we emulate it with stock SQLite + Fernet (AES-128-CBC +
HMAC): every transaction row is encrypted before it touches disk and decrypted
only in memory. The key would live in the Android Keystore; here it comes from
an env var / ephemeral key so raw spend data is never stored in the clear.
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime

from cryptography.fernet import Fernet

import config


def _load_key() -> bytes:
    env = os.environ.get(config.LOCAL_STORAGE_KEY_ENV)
    if env:
        return env.encode() if len(env) == 44 else Fernet.generate_key()
    return Fernet.generate_key()


class EncryptedStore:
    """One encrypted SQLite database per device."""

    def __init__(self, device_id: str, path: str | None = None,
                 key: bytes | None = None):
        self.device_id = device_id
        self.path = path or ":memory:"
        self._fernet = Fernet(key or _load_key())
        self._conn = sqlite3.connect(self.path)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS txns ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, blob BLOB)"
        )
        self._conn.commit()

    def add(self, txn: dict) -> None:
        payload = json.dumps(txn, default=str).encode("utf-8")
        token = self._fernet.encrypt(payload)
        ts = txn.get("ts")
        ts = ts.isoformat() if isinstance(ts, datetime) else str(ts)
        self._conn.execute(
            "INSERT INTO txns (ts, blob) VALUES (?, ?)", (ts, token)
        )

    def add_many(self, txns: list[dict]) -> None:
        for t in txns:
            self.add(t)
        self._conn.commit()

    def all(self) -> list[dict]:
        rows = self._conn.execute("SELECT blob FROM txns ORDER BY ts").fetchall()
        out = []
        for (blob,) in rows:
            data = json.loads(self._fernet.decrypt(blob).decode("utf-8"))
            if isinstance(data.get("ts"), str):
                try:
                    data["ts"] = datetime.fromisoformat(data["ts"])
                except ValueError:
                    pass
            out.append(data)
        return out

    def count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM txns").fetchone()[0]

    def close(self) -> None:
        self._conn.close()
