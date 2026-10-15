"""On-device recurring / frequent payment detection.

Rule-based and cheap: groups debits by (vendor, rounded amount), then flags a
group as *recurring* when it repeats often enough at a regular cadence (low
coefficient-of-variation on the inter-payment gaps) — e.g. rent, subscriptions,
utility bills. Groups that are frequent but irregular are surfaced separately so
the app can nudge on "you spend here a lot".
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

import config


@dataclass
class RecurringPayment:
    vendor: str
    category: str
    typical_amount: float
    count: int
    period_days: float
    regularity: float          # 1 - CoV of gaps; higher = more regular
    kind: str                  # "recurring" | "frequent"
    monthly_estimate: float


def detect(transactions: list[dict]) -> list[RecurringPayment]:
    groups: dict[str, list[dict]] = {}
    for t in transactions:
        if t.get("is_credit"):
            continue
        # Group by vendor: a monthly bill keeps the same payee even when the
        # amount drifts slightly, so vendor is the reliable recurrence key.
        groups.setdefault(t["vendor"], []).append(t)

    results: list[RecurringPayment] = []
    for vendor, rows in groups.items():
        if len(rows) < config.RECURRING_MIN_OCCURRENCES:
            continue
        rows.sort(key=lambda t: t["ts"])
        times = [t["ts"] for t in rows]
        gaps = np.array([(times[i + 1] - times[i]).days
                         for i in range(len(times) - 1)], dtype=float)
        gaps = gaps[gaps > 0]
        if len(gaps) == 0:
            continue
        mean_gap = float(gaps.mean())
        cov = float(gaps.std() / mean_gap) if mean_gap > 0 else 1.0
        amounts = np.array([t["amount"] for t in rows])
        typical = float(np.median(amounts))
        monthly = typical * (30.0 / mean_gap) if mean_gap > 0 else typical

        is_regular = cov <= config.RECURRING_INTERVAL_TOL and mean_gap >= 5
        results.append(
            RecurringPayment(
                vendor=vendor,
                category=rows[0]["category"],
                typical_amount=typical,
                count=len(rows),
                period_days=mean_gap,
                regularity=max(0.0, 1.0 - cov),
                kind="recurring" if is_regular else "frequent",
                monthly_estimate=monthly,
            )
        )
    results.sort(key=lambda r: (r.kind != "recurring", -r.monthly_estimate))
    return results
