"""On-device anomaly detection — Z-score / robust-Z outlier flagging.

Technologies.pdf choice: "Z-score seems to be the way to go because of cheap
on-device compute." We flag a transaction as anomalous when its amount is a
statistical outlier *within its own spend category* (a Rs.3,000 restaurant bill
is odd; a Rs.3,000 rent payment is not), using the robust median/MAD variant so
a single huge spend does not inflate the threshold.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import rankdata

import config


import math


@dataclass
class AnomalyFlag:
    index: int
    category: str
    amount: float
    z: float
    reason: str
    p_value: float = 0.0
    severity: str = "ELEVATED"


def _robust_z(values: np.ndarray) -> np.ndarray:
    """Median/MAD-based z-score (resistant to the very outliers we hunt)."""
    med = np.median(values)
    mad = np.median(np.abs(values - med))
    if mad < 1e-9:
        std = values.std()
        if std < 1e-9:
            return np.zeros_like(values)
        return (values - values.mean()) / std
    return 0.6745 * (values - med) / mad


def _p_value(abs_z: float) -> float:
    """Two-tailed p-value for normal approximation."""
    try:
        return float(math.erfc(abs_z / math.sqrt(2.0)))
    except Exception:
        return 0.0


def _severity(abs_z: float) -> str:
    """Industrial severity grading based on sigma distance."""
    if abs_z >= 6.0:
        return "CRITICAL"
    if abs_z >= 4.0:
        return "ELEVATED"
    return "LOW"


def detect(transactions: list[dict],
           z_threshold: float = config.ANOMALY_Z_THRESHOLD) -> list[AnomalyFlag]:
    """Return anomaly flags for a device's debit transactions.

    `transactions` items need keys: amount, category, is_credit.
    """
    flags: list[AnomalyFlag] = []
    debits = [(i, t) for i, t in enumerate(transactions) if not t.get("is_credit")]

    by_cat: dict[str, list[tuple[int, dict]]] = {}
    for i, t in debits:
        by_cat.setdefault(t["category"], []).append((i, t))

    for cat, rows in by_cat.items():
        if len(rows) < 4:
            continue
        amounts = np.array([t["amount"] for _, t in rows])
        z = _robust_z(amounts)
        for (idx, t), zi in zip(rows, z):
            abs_z = abs(zi)
            if abs_z >= z_threshold:
                pval = _p_value(abs_z)
                sev = _severity(abs_z)
                flags.append(
                    AnomalyFlag(
                        index=idx, category=cat, amount=t["amount"], z=float(zi),
                        reason=f"{t['amount']:.0f} is {zi:+.1f}σ vs typical {cat} spend ({sev})",
                        p_value=round(pval, 6),
                        severity=sev,
                    )
                )
    return flags


def anomaly_scores(transactions: list[dict]) -> np.ndarray:
    """Continuous |robust-z| score per transaction (for AUC evaluation)."""
    scores = np.zeros(len(transactions))
    by_cat: dict[str, list[int]] = {}
    for i, t in enumerate(transactions):
        if t.get("is_credit"):
            continue
        by_cat.setdefault(t["category"], []).append(i)
    for cat, idxs in by_cat.items():
        if len(idxs) < 4:
            continue
        amounts = np.array([transactions[i]["amount"] for i in idxs])
        z = np.abs(_robust_z(amounts))
        for i, zi in zip(idxs, z):
            scores[i] = zi
    return scores


def local_auc(scores: np.ndarray, labels: np.ndarray) -> float | None:
    """On-device AUC of the anomaly score against ground-truth labels (1 =
    genuinely anomalous, 0 = normal), via the rank-sum (Mann-Whitney U)
    identity — no sklearn dependency, exact for ties via averaged ranks.

    Returns None when the device has no examples of one of the two classes
    (AUC is undefined). Only this single scalar is ever aggregated centrally —
    the per-transaction scores/labels behind it never leave the device.
    """
    labels = np.asarray(labels)
    pos = int((labels == 1).sum())
    neg = int((labels == 0).sum())
    if pos == 0 or neg == 0:
        return None
    ranks = rankdata(scores)
    r_pos = ranks[labels == 1].sum()
    auc = (r_pos - pos * (pos + 1) / 2.0) / (pos * neg)
    return float(auc)

