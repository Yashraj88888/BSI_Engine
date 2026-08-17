"""Cloud insights aggregation.

Combines the privacy-safe device summaries, federated-round history, group-split
graph features and distillation report into the single analytics payload the
dashboard renders — region-wise, time-wise and category-wise — never exposing an
individual user's raw transactions.
"""
from __future__ import annotations

from datetime import datetime

import config


def _merge_totals(dst: dict, src: dict) -> None:
    for k, v in src.items():
        dst[k] = dst.get(k, 0.0) + v


def build_insights(summaries: list, fl_history: list, graph_features: dict,
                   distill_report) -> dict:
    """Return the full dashboard payload as a JSON-serialisable dict.

    `summaries` are CloudSummary objects; `fl_history` are RoundReport objects.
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
        for i in range(24):
            hour_hist[i] += s.hour_histogram[i]
        for i in range(7):
            dow_hist[i] += s.dow_histogram[i]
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

    # Region-wise top category.
    region_rows = []
    for region, spend in sorted(region_spend.items(), key=lambda kv: -kv[1]):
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

    fl_rows = [{
        "round": r.round,
        "participants": len(r.participants),
        "accuracy": round(r.global_accuracy, 4),
        "epsilon": round(r.epsilon, 3),
        "gate_passed": r.gate_passed,
        "regions": r.regions,
    } for r in fl_history]

    final_acc = fl_history[-1].global_accuracy if fl_history else 0.0
    final_eps = fl_history[-1].epsilon if fl_history else 0.0

    # Federated exchange — the actual weights/biases the phones transmitted in
    # the most recent round (clipped, DP-bounded deltas; never raw data).
    last_updates = fl_history[-1].updates if fl_history else []
    federated_exchange = {
        "round": fl_history[-1].round if fl_history else 0,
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

    return {
        "schema_version": "1.0",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "model_package": {
            "model_version": config.MODEL_VERSION,
            "round_completed": fl_history[-1].round if fl_history else 0,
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
            "final_accuracy": round(final_acc, 4),
            "accuracy_target": config.GATE_MIN_ACCURACY,
            "cumulative_epsilon": round(final_eps, 3),
            "delta": config.DP_DELTA,
            "secure_aggregation": config.SECURE_AGG_ENABLED,
            "noise_multiplier": config.DP_NOISE_MULTIPLIER,
        },
        "federated_exchange": federated_exchange,
    }
