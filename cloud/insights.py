"""Cloud insights aggregation.

Combines the privacy-safe device summaries, federated-round history, group-split
graph features and distillation report into the single analytics payload the
dashboard renders — region-wise, time-wise and category-wise — never exposing an
individual user's raw transactions.

Output is deterministic for the same input: rounds are sorted by round number,
region rows break spend ties alphabetically, histograms are padded/truncated to
their fixed lengths, and every fl_history[-1] access is guarded against an
empty history.
"""
from __future__ import annotations

from datetime import datetime

import config


def _merge_totals(dst: dict, src: dict) -> None:
    for k, v in src.items():
        dst[k] = dst.get(k, 0.0) + v


def _safe_histogram(h, length: int) -> list:
    """Pad or truncate a histogram to exactly `length` elements. A non-list
    (or a short list) becomes zeros — aggregation must never IndexError."""
    if not isinstance(h, list):
        return [0.0] * length
    if len(h) >= length:
        return h[:length]
    return h + [0.0] * (length - len(h))


def _fleet_summary(payload: dict, round_metrics: dict) -> dict:
    """Derived KPI block, computed only from data already in the payload."""
    eps = payload.get("federated", {}).get("cumulative_epsilon", 0.0)
    if eps >= config.DP_EPSILON_BUDGET:
        budget_health = "exhausted"
    elif eps >= config.DP_EPSILON_BUDGET - 1.0:
        budget_health = "warning"
    else:
        budget_health = "healthy"

    # max() returns the first maximum, so an all-zero time_of_day yields
    # hour 0 — the documented "no data" convention.
    peak_hour = max(payload.get("time_of_day", []),
                    key=lambda e: e.get("amount", 0.0),
                    default={"hour": 0}).get("hour", 0)
    peak_day = max(payload.get("day_of_week", []),
                   key=lambda e: e.get("amount", 0.0),
                   default={"day": "Mon"}).get("day", "Mon")
    top_category = max(payload.get("category_breakdown", []),
                       key=lambda e: e.get("amount", 0.0),
                       default={"category": "-"}).get("category", "-")

    income = payload.get("fleet", {}).get("total_income", 0.0)
    spend = payload.get("fleet", {}).get("total_spend", 0.0)
    savings_rate = round((income - spend) / income, 3) if income else 0.0

    return {
        "accuracy_trend": round_metrics.get("accuracy_trend", "stable"),
        "budget_health": budget_health,
        "gate_pass_rate": round_metrics.get("gate_pass_rate", 0.0),
        "peak_spend_hour": peak_hour,
        "peak_spend_day": peak_day,
        "top_category": top_category,
        "savings_rate": savings_rate,
    }


def build_insights(summaries: list, fl_history: list, graph_features: dict,
                   distill_report, round_metrics: dict) -> dict:
    """Return the full dashboard payload as a JSON-serialisable dict.

    `summaries` are CloudSummary objects; `fl_history` are valid RoundReport
    objects (corrupt rounds are filtered by the aggregator); `round_metrics`
    is the aggregator's round-level KPI dict.
    """
    category_totals: dict[str, float] = {}
    hour_hist = [0.0] * 24
    dow_hist = [0.0] * 7
    region_spend: dict[str, float] = {}
    region_income: dict[str, float] = {}
    region_category: dict[str, dict[str, float]] = {}
    region_devices: dict[str, int] = {}

    total_spend = total_income = 0.0
    total_anomalies = 0
    total_recurring_monthly = 0.0
    total_forecast = 0.0

    for s in summaries:
        _merge_totals(category_totals, s.category_totals)
        hh = _safe_histogram(s.hour_histogram, 24)
        dh = _safe_histogram(s.dow_histogram, 7)
        for i in range(24):
            hour_hist[i] += hh[i]
        for i in range(7):
            dow_hist[i] += dh[i]
        region_spend[s.region] = region_spend.get(s.region, 0.0) + s.total_spend
        region_income[s.region] = region_income.get(s.region, 0.0) + s.total_income
        region_devices[s.region] = region_devices.get(s.region, 0) + 1
        region_category.setdefault(s.region, {})
        _merge_totals(region_category[s.region], s.category_totals)

        total_spend += s.total_spend
        total_income += s.total_income
        total_anomalies += s.anomaly_count
        total_recurring_monthly += s.recurring_monthly
        total_forecast += s.forecast_next_30d

    # Deterministic ordering: spend DESC, then region ASC so ties break
    # alphabetically regardless of input dict order.
    region_rows = []
    for region, spend in sorted(region_spend.items(),
                                key=lambda kv: (-kv[1], kv[0])):
        cats = region_category.get(region, {})
        top_cat = max(cats, key=cats.get) if cats else "-"
        region_rows.append({
            "region": region,
            "devices": region_devices.get(region, 0),
            "spend": round(spend, 2),
            "income": round(region_income.get(region, 0.0), 2),
            "top_category": top_cat,
            "avg_spend_per_device": round(spend / max(1, region_devices.get(region, 1)), 2),
        })

    dow_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    # Deterministic round ordering regardless of input order.
    sorted_history = sorted(fl_history, key=lambda r: r.round) if fl_history else []

    fl_rows = [{
        "round": r.round,
        "participants": len(r.participants),
        "accuracy": round(r.global_accuracy, 4),
        "epsilon": round(r.epsilon, 3),
        "gate_passed": r.gate_passed,
        "regions": r.regions,
    } for r in sorted_history]

    final_acc = sorted_history[-1].global_accuracy if sorted_history else 0.0
    final_eps = sorted_history[-1].epsilon if sorted_history else 0.0

    # Federated exchange — the actual weights/biases the phones transmitted in
    # the most recent round (clipped, DP-bounded deltas; never raw data).
    last_updates = sorted_history[-1].updates if sorted_history else []
    federated_exchange = {
        "round": sorted_history[-1].round if sorted_history else 0,
        "participants": [{
            "device": u["device"],
            "region": u["region"],
            "local_examples": u["n_examples"],
            "params_sent": u["params_sent"],
            "weight_delta_l2": u["weight_delta_l2"],
            "bias_delta_l2": u["bias_delta_l2"],
            "update_l2": u["update_l2"],
        } for u in last_updates],
    }

    payload = {
        "schema_version": "1.0",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "model_package": {
            "model_version": config.MODEL_VERSION,
            "round_completed": sorted_history[-1].round if sorted_history else 0,
            "accuracy": round(final_acc, 4),
            "student_teacher_agreement": round(distill_report.agreement, 4),
            "inference_ms": round(distill_report.inference_ms, 3),
            "latency_budget_ms": config.GATE_MAX_LATENCY_MS,
            "meets_latency_budget":
                distill_report.inference_ms <= config.GATE_MAX_LATENCY_MS,
            "distillation_temperature": distill_report.temperature,
        },
        "fleet": {
            "devices": len(summaries),
            "total_spend": round(total_spend, 2),
            "total_income": round(total_income, 2),
            "net_savings": round(total_income - total_spend, 2),
            "anomalies_flagged": total_anomalies,
            "recurring_monthly_commit": round(total_recurring_monthly, 2),
            "forecast_next_30d": round(total_forecast, 2),
        },
        "category_breakdown": [
            {"category": c, "amount": round(category_totals.get(c, 0.0), 2)}
            for c in config.CATEGORIES if category_totals.get(c, 0.0) > 0
        ],
        "time_of_day": [{"hour": h, "amount": round(hour_hist[h], 2)}
                        for h in range(24)],
        "day_of_week": [{"day": dow_labels[i], "amount": round(dow_hist[i], 2)}
                        for i in range(7)],
        "regions": region_rows,
        "graph_metrics": graph_features,
        "federated": {
            "rounds": fl_rows,
            "no_rounds": len(sorted_history) == 0,
            "final_accuracy": round(final_acc, 4),
            "accuracy_target": config.GATE_MIN_ACCURACY,
            "cumulative_epsilon": round(final_eps, 3),
            "delta": config.DP_DELTA,
            "secure_aggregation": config.SECURE_AGG_ENABLED,
            "noise_multiplier": config.DP_NOISE_MULTIPLIER,
            "round_metrics": round_metrics,
        },
        "federated_exchange": federated_exchange,
    }

    payload["fleet_summary"] = _fleet_summary(payload, round_metrics)
    return payload