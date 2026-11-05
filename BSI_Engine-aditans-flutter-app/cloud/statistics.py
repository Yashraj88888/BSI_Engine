"""Behavioural Spend Statistics Engine.

Turns every device's privacy-safe `CloudSummary` aggregate (never a raw
transaction) into population-level, statistically grounded behavioural
insights: category economics, vendor concentration, timing/frequency
patterns, savings behaviour, regional differences, category co-occurrence and
data-driven spending cohorts. This is the "detailed, Palantir-style analysis"
layer — every number here is derived from on-device aggregates, never rows.

Statistical techniques used (all pure numpy/scipy/scikit-learn, no PII):
  - share-of-wallet, mean/std, percentiles per category
  - Gini coefficient (category-level and population-level spend/income
    inequality) — the standard economics measure of concentration/inequality
  - Herfindahl-Hirschman Index (HHI) for vendor concentration (0-10000, the
    same index the US DOJ uses for market concentration)
  - z-scores for region-vs-population comparison (identifies statistically
    unusual regions rather than eyeballing raw totals)
  - Pearson correlation across devices' category-share vectors (reveals which
    spending habits co-occur — "spending personas")
  - k-means clustering on category-share vectors -> behavioural cohorts
  - rank-based AUC (already computed on-device, aggregated as a mean) for
    anomaly-detector quality, and MAPE for forecast quality
"""
from __future__ import annotations

import numpy as np
from sklearn.cluster import KMeans

import config

DOW_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _gini(values: np.ndarray) -> float:
    """Gini coefficient of inequality (0 = perfectly equal, 1 = maximally
    concentrated). Standard economics formula on non-negative values."""
    x = np.sort(np.asarray(values, dtype=float))
    x = x[x >= 0]
    n = len(x)
    if n == 0 or x.sum() <= 0:
        return 0.0
    idx = np.arange(1, n + 1)
    return float((2.0 * np.sum(idx * x) - (n + 1) * np.sum(x)) / (n * np.sum(x)))


def _category_statistics(summaries: list) -> list[dict]:
    per_device_cat = {c: [] for c in config.CATEGORIES}
    totals = {c: 0.0 for c in config.CATEGORIES}
    devices_using = {c: 0 for c in config.CATEGORIES}
    grand_total = 0.0
    for s in summaries:
        grand_total += s.total_spend
        for c in config.CATEGORIES:
            amt = s.category_totals.get(c, 0.0)
            per_device_cat[c].append(amt)
            totals[c] += amt
            if amt > 0:
                devices_using[c] += 1

    rows = []
    for c in config.CATEGORIES:
        if totals[c] <= 0:
            continue
        arr = np.array(per_device_cat[c])
        rows.append({
            "category": c,
            "total": round(totals[c], 2),
            "share_of_wallet_pct": round(totals[c] / grand_total * 100, 2)
                                  if grand_total > 0 else 0.0,
            "mean_per_device": round(float(arr.mean()), 2),
            "std_across_devices": round(float(arr.std()), 2),
            "gini_across_devices": round(_gini(arr), 4),
            "devices_using": devices_using[c],
        })
    rows.sort(key=lambda r: -r["total"])
    return rows


def _vendor_leaderboard(summaries: list) -> dict:
    spend: dict[str, float] = {}
    freq: dict[str, int] = {}
    for s in summaries:
        for v, amt in s.vendor_totals.items():
            spend[v] = spend.get(v, 0.0) + amt
        for v, c in s.vendor_counts.items():
            freq[v] = freq.get(v, 0) + c

    total = sum(spend.values())
    hhi = sum((amt / total * 100) ** 2 for amt in spend.values()) if total > 0 else 0.0
    top_spend = sorted(spend.items(), key=lambda kv: -kv[1])[:15]
    top_freq = sorted(freq.items(), key=lambda kv: -kv[1])[:15]
    return {
        "top_by_spend": [{"vendor": v, "amount": round(a, 2)} for v, a in top_spend],
        "top_by_frequency": [{"vendor": v, "count": c} for v, c in top_freq],
        "concentration_hhi": round(hhi, 1),
        "n_unique_vendors_observed": len(spend),
        "note": f"Approximate — each device reports only its top "
                f"{config.VENDOR_TOP_N} vendors by spend/frequency.",
    }


def _amount_distribution(summaries: list) -> dict:
    valid_items = [
        (float(s.amount_stats.get("mean", 0.0)),
         float(s.amount_stats.get("median", 0.0)),
         float(getattr(s, "n_transactions", 1) or 1))
        for s in summaries
        if getattr(s, "amount_stats", None) and isinstance(s.amount_stats, dict) and s.amount_stats
    ]
    if valid_items:
        means = np.array([item[0] for item in valid_items], dtype=float)
        medians = np.array([item[1] for item in valid_items], dtype=float)
        weights = np.array([item[2] for item in valid_items], dtype=float)
    else:
        means = np.array([], dtype=float)
        medians = np.array([], dtype=float)
        weights = np.array([], dtype=float)

    def _pct(arr: np.ndarray, q: float) -> float:
        return round(float(np.percentile(arr, q)), 2) if len(arr) else 0.0

    weighted_mean = (float(np.average(means, weights=weights))
                     if len(means) and weights.sum() > 0 else (float(np.mean(means)) if len(means) else 0.0))
    return {
        "fleet_weighted_mean_txn": round(weighted_mean, 2),
        "device_mean_txn_percentiles": {
            "p25": _pct(means, 25), "p50": _pct(means, 50),
            "p75": _pct(means, 75), "p90": _pct(means, 90),
        },
        "device_median_txn_percentiles": {
            "p25": _pct(medians, 25), "p50": _pct(medians, 50),
            "p75": _pct(medians, 75), "p90": _pct(medians, 90),
        },
    }


def _timing_patterns(summaries: list) -> dict:
    hour_hist = np.zeros(24)
    dow_hist = np.zeros(7)
    dom_hist = np.zeros(31)
    for s in summaries:
        hour_hist += np.array(s.hour_histogram)
        dow_hist += np.array(s.dow_histogram)
        if s.dom_histogram:
            dom_hist += np.array(s.dom_histogram)

    peak_hour = int(np.argmax(hour_hist))
    peak_dow = int(np.argmax(dow_hist))
    total = float(dow_hist.sum())
    weekend_share = ((dow_hist[5] + dow_hist[6]) / total * 100) if total > 0 else 0.0
    top_days = [
        {"day_of_month": int(i) + 1, "amount": round(float(dom_hist[i]), 2)}
        for i in np.argsort(-dom_hist)[:5] if dom_hist[i] > 0
    ]
    return {
        "peak_hour": peak_hour,
        "peak_hour_amount": round(float(hour_hist[peak_hour]), 2),
        "peak_weekday": DOW_LABELS[peak_dow],
        "weekend_share_pct": round(float(weekend_share), 2),
        "salary_day_top_days": top_days,
    }


def _frequency_patterns(summaries: list) -> dict:
    n_txns = [s.n_transactions for s in summaries]
    gaps = [s.inter_txn_gap_days.get("mean_days", 0.0) for s in summaries
            if s.inter_txn_gap_days]
    recurring_vals = [s.recurring_monthly for s in summaries]
    total_income = sum(s.total_income for s in summaries)
    total_recurring = sum(recurring_vals)
    return {
        "avg_transactions_per_device": round(float(np.mean(n_txns)), 1) if n_txns else 0.0,
        "avg_inter_txn_gap_days": round(float(np.mean(gaps)), 2) if gaps else 0.0,
        "avg_recurring_monthly": round(float(np.mean(recurring_vals)), 2)
                                if recurring_vals else 0.0,
        "recurring_share_of_income_pct": round(total_recurring / total_income * 100, 2)
                                         if total_income > 0 else 0.0,
    }


def _savings_analysis(summaries: list) -> dict:
    rates = [s.savings_rate * 100 for s in summaries if s.savings_rate is not None]
    arr = np.array(rates)

    def _pct(q: float) -> float:
        return round(float(np.percentile(arr, q)), 2) if len(arr) else 0.0

    return {
        "population_mean_savings_rate_pct": round(float(arr.mean()), 2) if len(arr) else 0.0,
        "p25": _pct(25), "p50": _pct(50), "p75": _pct(75), "p90": _pct(90),
        "n_devices_with_income": len(rates),
    }


def _regional_statistics(summaries: list) -> list[dict]:
    by_region: dict[str, list[float]] = {}
    for s in summaries:
        by_region.setdefault(s.region, []).append(s.total_spend)
    all_spend = np.array([s.total_spend for s in summaries])
    pop_mean, pop_std = float(all_spend.mean()), float(all_spend.std())

    rows = []
    for region, spends in by_region.items():
        arr = np.array(spends)
        mean_spend = float(arr.mean())
        z = (mean_spend - pop_mean) / pop_std if pop_std > 0 else 0.0
        rows.append({
            "region": region,
            "devices": len(arr),
            "mean_spend": round(mean_spend, 2),
            "std_spend": round(float(arr.std()), 2),
            "z_score_vs_population": round(float(z), 3),
        })
    rows.sort(key=lambda r: -r["z_score_vs_population"])
    return rows


def _category_correlation(summaries: list) -> dict:
    cats = config.CATEGORIES
    rows = []
    for s in summaries:
        if s.total_spend <= 0:
            continue
        rows.append([s.category_totals.get(c, 0.0) / s.total_spend for c in cats])
    empty = {"top_positive_pairs": [], "top_negative_pairs": []}
    if len(rows) < 5:
        return empty

    M = np.array(rows)
    valid = M.std(axis=0) > 1e-9
    valid_cats = [c for c, v in zip(cats, valid) if v]
    if len(valid_cats) < 2:
        return empty

    corr = np.corrcoef(M[:, valid].T)
    pairs = [
        (valid_cats[i], valid_cats[j], float(corr[i, j]))
        for i in range(len(valid_cats)) for j in range(i + 1, len(valid_cats))
    ]
    pairs.sort(key=lambda p: -p[2])
    top_pos = [{"category_a": a, "category_b": b, "correlation": round(c, 3)}
              for a, b, c in pairs if c > 0][:5]
    top_neg = sorted([p for p in pairs if p[2] < 0], key=lambda p: p[2])[:5]
    top_neg = [{"category_a": a, "category_b": b, "correlation": round(c, 3)}
              for a, b, c in top_neg]
    return {"top_positive_pairs": top_pos, "top_negative_pairs": top_neg}


# Fixed, largely involuntary commitments (rent, bills, transfers) dominate
# everyone's wallet share almost equally, which would otherwise swamp
# clustering and label every cohort identically. Segmenting on DISCRETIONARY
# share instead surfaces the behavioural differences that actually vary
# person to person (food vs. shopping vs. entertainment vs. health, etc).
_DISCRETIONARY_CATEGORIES = [
    c for c in config.CATEGORIES
    if c not in ("Rent", "Utilities", "Transfer", "Income")
]


def _cohort_segmentation(summaries: list, k: int) -> dict:
    """k-means over each device's z-scored DISCRETIONARY category shares.

    Raw share-of-wallet clustering is dominated by whichever category simply
    costs more per transaction (e.g. Shopping) — nearly every device would be
    "Shopping-led" regardless of its actual habits. Standardising each
    category to population mean 0 / std 1 first (the textbook k-means
    preprocessing step) instead surfaces *relative* over-indexing — who
    spends unusually much on Food/Health/Entertainment relative to their
    peers — which is what a genuine behavioural persona means.
    """
    cats = _DISCRETIONARY_CATEGORIES
    shares, idx_map = [], []
    for i, s in enumerate(summaries):
        disc_total = sum(s.category_totals.get(c, 0.0) for c in cats)
        if disc_total <= 0:
            continue
        shares.append([s.category_totals.get(c, 0.0) / disc_total for c in cats])
        idx_map.append(i)

    if len(shares) < max(3 * k, 6):
        return {"k": 0, "cohorts": []}

    S = np.array(shares)
    mean, std = S.mean(axis=0), S.std(axis=0)
    std_safe = np.where(std > 1e-9, std, 1.0)
    Z = (S - mean) / std_safe

    k_eff = min(k, len(shares))
    labels = KMeans(n_clusters=k_eff, n_init=10,
                    random_state=config.RANDOM_SEED).fit_predict(Z)

    cohorts = []
    for cluster_id in range(k_eff):
        mask = labels == cluster_id
        members = [idx_map[i] for i in range(len(labels)) if mask[i]]
        if not members:
            continue
        mean_z = Z[mask].mean(axis=0)
        top_cats = [cats[i] for i in np.argsort(-mean_z)[:2] if mean_z[i] > 0.1]
        avg_spend = float(np.mean([summaries[i].total_spend for i in members]))
        savings = [summaries[i].savings_rate for i in members
                  if summaries[i].savings_rate is not None]
        avg_savings = float(np.mean(savings)) * 100 if savings else None
        cohorts.append({
            "cohort_id": int(cluster_id),
            "size": len(members),
            "top_categories": top_cats,
            "avg_spend": round(avg_spend, 2),
            "avg_savings_rate_pct": round(avg_savings, 2) if avg_savings is not None else None,
            "label": (" & ".join(top_cats) + "-over-indexed spenders") if top_cats
                    else f"Balanced spenders (cohort {cluster_id})",
        })
    cohorts.sort(key=lambda c: -c["size"])
    return {"k": k_eff, "cohorts": cohorts}


def _inequality(summaries: list) -> dict:
    spend = np.array([s.total_spend for s in summaries])
    income = np.array([s.total_income for s in summaries])
    return {
        "spend_gini": round(_gini(spend), 4),
        "income_gini": round(_gini(income), 4),
    }


def _anomaly_overview(summaries: list) -> dict:
    total_anom = sum(s.anomaly_count for s in summaries)
    total_txns = sum(s.n_transactions for s in summaries)
    aucs = [s.anomaly_auc for s in summaries if s.anomaly_auc is not None]
    mean_auc = float(np.mean(aucs)) if aucs else None
    return {
        "total_anomalies": total_anom,
        "anomaly_rate_per_1000_txns": round(total_anom / total_txns * 1000, 2)
                                     if total_txns > 0 else 0.0,
        "mean_local_auc": round(mean_auc, 4) if mean_auc is not None else None,
        "devices_with_measurable_auc": len(aucs),
        "gate_target": config.GATE_MIN_ANOMALY_AUC,
        "gate_passed": bool(mean_auc is not None and mean_auc >= config.GATE_MIN_ANOMALY_AUC),
    }


def _forecast_overview(summaries: list) -> dict:
    mapes = [s.forecast_mape for s in summaries if s.forecast_mape is not None]
    arr = np.array(mapes)
    median_mape = float(np.median(arr)) if len(arr) else None
    return {
        "mean_mape_pct": round(float(arr.mean()) * 100, 2) if len(arr) else 0.0,
        "median_mape_pct": round(median_mape * 100, 2) if median_mape is not None else 0.0,
        "gate_target_pct": round(config.GATE_MAX_FORECAST_MAPE * 100, 2),
        "gate_passed": bool(median_mape is not None
                            and median_mape <= config.GATE_MAX_FORECAST_MAPE),
    }


def build_behavioural_statistics(summaries: list) -> dict:
    """Full population-level behavioural analysis from privacy-safe device
    summaries: amount, vendor, timing, frequency, category — all traced."""
    return {
        "category_statistics": _category_statistics(summaries),
        "vendor_leaderboard": _vendor_leaderboard(summaries),
        "amount_distribution": _amount_distribution(summaries),
        "timing_patterns": _timing_patterns(summaries),
        "frequency_patterns": _frequency_patterns(summaries),
        "savings_analysis": _savings_analysis(summaries),
        "regional_statistics": _regional_statistics(summaries),
        "category_correlation": _category_correlation(summaries),
        "cohort_segmentation": _cohort_segmentation(summaries, config.COHORT_K),
        "inequality": _inequality(summaries),
        "anomaly_overview": _anomaly_overview(summaries),
        "forecast_overview": _forecast_overview(summaries),
    }
