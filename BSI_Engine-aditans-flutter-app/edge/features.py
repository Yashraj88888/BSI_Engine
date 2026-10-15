"""Feature engineering for the shared federated spend-category model.

Converts a structured transaction into a fixed-length numeric vector. Uses the
hashing trick for vendors (replaces XGBoost's manual per-merchant feature
engineering, Technologies.pdf) so the feature space is bounded and identical on
every device without sharing a vendor vocabulary.
"""
from __future__ import annotations

import hashlib
import math
from datetime import datetime

import numpy as np

import config

# Dense numeric block laid out before the hashed-vendor and one-hot blocks.
_DENSE = [
    "log_amount",
    "amount_frac",
    "hour_sin",
    "hour_cos",
    "dow_sin",
    "dow_cos",
    "is_weekend",
    "day_of_month",
    "is_round_amount",
    "is_credit",
]

FEATURE_DIM = len(_DENSE) + config.VENDOR_HASH_DIM + len(config.CHANNELS)


def _vendor_hash(vendor: str) -> int:
    h = hashlib.md5(vendor.lower().strip().encode("utf-8")).hexdigest()
    return int(h, 16) % config.VENDOR_HASH_DIM


def transaction_features(
    *, amount: float, vendor: str, channel: str, ts: datetime, is_credit: bool
) -> np.ndarray:
    """Return the model feature vector for one transaction."""
    vec = np.zeros(FEATURE_DIM, dtype=np.float64)

    # --- dense block ---
    amount = max(amount, 1.0)
    vec[0] = math.log1p(amount) / 12.0                 # scaled log amount
    vec[1] = (amount - math.floor(amount))             # sub-rupee fraction
    hour = ts.hour + ts.minute / 60.0
    vec[2] = math.sin(2 * math.pi * hour / 24)
    vec[3] = math.cos(2 * math.pi * hour / 24)
    dow = ts.weekday()
    vec[4] = math.sin(2 * math.pi * dow / 7)
    vec[5] = math.cos(2 * math.pi * dow / 7)
    vec[6] = 1.0 if dow >= 5 else 0.0
    vec[7] = ts.day / 31.0
    vec[8] = 1.0 if abs(amount - round(amount / 10) * 10) < 1e-6 else 0.0
    vec[9] = 1.0 if is_credit else 0.0

    # --- hashed vendor block ---
    vec[len(_DENSE) + _vendor_hash(vendor)] = 1.0

    # --- channel one-hot ---
    ch_base = len(_DENSE) + config.VENDOR_HASH_DIM
    if channel in config.CHANNELS:
        vec[ch_base + config.CHANNELS.index(channel)] = 1.0

    return vec


def batch_features(rows: list[dict]) -> np.ndarray:
    """Vectorise a list of transaction dicts (keys: amount, vendor, channel,
    ts (datetime), is_credit)."""
    if not rows:
        return np.zeros((0, FEATURE_DIM))
    return np.vstack([transaction_features(**r) for r in rows])
