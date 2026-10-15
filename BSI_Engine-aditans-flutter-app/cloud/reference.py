"""Ground-truth reference snapshot — for the demo comparison page only.

Builds fleet-wide aggregates directly from the raw, pre-privacy `Transaction`
records produced by `data/generate.py`, before any device ever parses, encrypts
or summarises them. This is what "the original data" looks like.

This module only exists because the whole fleet is simulated in a single
process for this prototype. In a real deployment nobody — not the developer,
not the cloud, not the dashboard — ever holds this raw, row-level view across
devices; each phone only ever has its own data. The comparison page uses this
reference purely to *prove*, side-by-side, that the dashboard's aggregated
numbers reconcile exactly with the underlying data, without ever exposing a
row beyond a small illustrative sample.
"""
from __future__ import annotations

from datetime import datetime

import config

DOW_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def build_raw_reference(fleet: dict, sample_device_ids: list[str] | None = None,
                        n_sample_txns: int = 8) -> dict:
    """`fleet` is the dict[device_id, list[Transaction]] from generate_fleet()."""
    category_totals: dict[str, float] = {}
    hour_hist = [0.0] * 24
    dow_hist = [0.0] * 7
    region_spend: dict[str, float] = {}
    region_income: dict[str, float] = {}
    region_category: dict[str, dict[str, float]] = {}
    region_devices: dict[str, int] = {}

    total_spend = total_income = 0.0
    n_transactions = 0

    for txns in fleet.values():
        region = txns[0].region if txns else config.REGIONS[0]
        region_devices[region] = region_devices.get(region, 0) + 1
        region_category.setdefault(region, {})
        for t in txns:
            n_transactions += 1
            if t.category == "Income":
                total_income += t.amount
                region_income[region] = region_income.get(region, 0.0) + t.amount
                continue
            total_spend += t.amount
            category_totals[t.category] = category_totals.get(t.category, 0.0) + t.amount
            region_spend[region] = region_spend.get(region, 0.0) + t.amount
            region_category[region][t.category] = (
                region_category[region].get(t.category, 0.0) + t.amount
            )
            hour_hist[t.ts.hour] += t.amount
            dow_hist[t.ts.weekday()] += t.amount

    region_rows = []
    for region, spend in sorted(region_spend.items(), key=lambda kv: -kv[1]):
        cats = region_category.get(region, {})
        top_cat = max(cats, key=cats.get) if cats else "-"
        devices = region_devices.get(region, 0)
        region_rows.append({
            "region": region,
            "devices": devices,
            "spend": round(spend, 2),
            "income": round(region_income.get(region, 0.0), 2),
            "top_category": top_cat,
            "avg_spend_per_device": round(spend / max(1, devices), 2),
        })

    sample_device_ids = sample_device_ids or list(fleet.keys())[:3]
    sample_devices = []
    for dev_id in sample_device_ids:
        txns = fleet.get(dev_id, [])
        sample_devices.append({
            "device_id": dev_id,
            "region": txns[0].region if txns else "-",
            "n_transactions": len(txns),
            "sample_transactions": [
                {
                    "ts": t.ts.isoformat(timespec="minutes"),
                    "vendor": t.vendor,
                    "amount": round(t.amount, 2),
                    "category": t.category,
                    "channel": t.channel,
                }
                for t in txns[:n_sample_txns]
            ],
        })

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "fleet": {
            "devices": len(fleet),
            "n_transactions": n_transactions,
            "total_spend": round(total_spend, 2),
            "total_income": round(total_income, 2),
        },
        "category_breakdown": [
            {"category": c, "amount": round(category_totals.get(c, 0.0), 2)}
            for c in config.CATEGORIES if category_totals.get(c, 0.0) > 0
        ],
        "time_of_day": [{"hour": h, "amount": round(hour_hist[h], 2)}
                        for h in range(24)],
        "day_of_week": [{"day": DOW_LABELS[i], "amount": round(dow_hist[i], 2)}
                        for i in range(7)],
        "regions": region_rows,
        "sample_devices": sample_devices,
    }
