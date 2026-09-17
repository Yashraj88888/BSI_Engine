"""Cloud aggregator — orchestrates the cloud-side processing (Stages 2-6).

Given the fleet's privacy-safe summaries, the trained federated model and the
round history, it: builds the group-split relational graph, distils the global
model into a mobile student, assembles the dashboard insights and persists a
snapshot to the cloud DB.

Inputs are validated up front (a bad summary or corrupt round is loud, never a
silent wrong answer); invalid rounds are skipped, and every output is
deterministic for the same input.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from types import SimpleNamespace

import config
from cloud import graph, insights, statistics
from cloud.db import CloudDB
from cloud.distill import distill, package_to_dict

# Fields a CloudSummary must carry for the aggregation loop (edge/device.py).
_SUMMARY_FIELDS = (
    "device_id", "region", "total_spend", "total_income", "anomaly_count",
    "recurring_monthly", "forecast_next_30d",
)

# Fields a RoundReport must carry (federated/server.py).
_ROUND_FIELDS = (
    "round", "participants", "regions", "global_accuracy", "epsilon",
    "gate_passed", "updates",
)


def _validate_fl_input(summaries: list, fl_server) -> None:
    """Reject malformed FL input before any processing. Raises ValueError."""
    if not isinstance(summaries, list) or len(summaries) == 0:
        raise ValueError("summaries must be a non-empty list of CloudSummary objects")
    for i, s in enumerate(summaries):
        for field in _SUMMARY_FIELDS:
            val = getattr(s, field, None)
            if val is None or (field == "device_id" and not val):
                raise ValueError(f"summary[{i}] missing or invalid required field {field!r}")
        hh = getattr(s, "hour_histogram", None)
        if not isinstance(hh, list) or len(hh) != 24:
            raise ValueError(f"summary[{i}].hour_histogram must be a list of "
                             "exactly 24 elements")
        dh = getattr(s, "dow_histogram", None)
        if not isinstance(dh, list) or len(dh) != 7:
            raise ValueError(f"summary[{i}].dow_histogram must be a list of "
                             "exactly 7 elements")
        if not isinstance(getattr(s, "category_totals", None), dict):
            raise ValueError(f"summary[{i}].category_totals must be a dict")
        if not isinstance(getattr(s, "split_events", None), list):
            raise ValueError(f"summary[{i}].split_events must be a list")

    history = getattr(fl_server, "history", None)
    if not isinstance(history, list):
        raise ValueError("fl_server.history must be a list (empty is allowed)")
    for i, r in enumerate(history):
        for field in _ROUND_FIELDS:
            if getattr(r, field, None) is None:
                raise ValueError(f"round[{i}] missing required field {field!r}")


def _is_valid_round(r) -> bool:
    """True if the round's metrics are usable (accuracy/epsilon/participants/
    updates all sane). Invalid rounds are skipped by the aggregator."""
    acc = getattr(r, "global_accuracy", None)
    if not isinstance(acc, (int, float)) or isinstance(acc, bool) \
            or not (0.0 <= acc <= 1.0):
        return False
    eps = getattr(r, "epsilon", None)
    if not isinstance(eps, (int, float)) or isinstance(eps, bool) or eps < 0:
        return False
    participants = getattr(r, "participants", None)
    if not isinstance(participants, list) or len(participants) == 0:
        return False
    updates = getattr(r, "updates", None)
    if not isinstance(updates, list):
        return False
    return True


def _region_participation(valid_rounds: list) -> dict[str, int]:
    """Total appearances of each region across all valid rounds."""
    counts: dict[str, int] = {}
    for r in valid_rounds:
        regions = getattr(r, "regions", {})
        if isinstance(regions, dict):
            for region, n in regions.items():
                counts[region] = counts.get(region, 0) + int(n)
        elif isinstance(regions, list):
            for region in regions:
                counts[region] = counts.get(region, 0) + 1
    return counts


def _aggregate_round_metrics(valid_rounds: list, total_rounds: int | None = None) -> dict:
    """Round-level KPIs computed from the valid rounds (sorted by round no.)."""
    total_rounds = total_rounds if total_rounds is not None else len(valid_rounds)
    ordered = sorted(valid_rounds, key=lambda r: r.round)
    n = len(ordered)
    accs = [r.global_accuracy for r in ordered]

    if n == 0:
        return {
            "total_rounds": total_rounds,
            "valid_rounds": 0,
            "gate_pass_rate": 0.0,
            "accuracy_trend": "stable",
            "best_accuracy": 0.0,
            "worst_accuracy": 0.0,
            "final_accuracy": 0.0,
            "final_epsilon": 0.0,
            "budget_exhausted": False,
            "region_participation": {},
        }

    half = n // 2
    first = sum(accs[:half]) / half if half else 0.0
    second = sum(accs[half:]) / (n - half)
    diff = second - first
    trend = "improving" if diff > 0.02 else "degrading" if diff < -0.02 else "stable"

    gate_rate = sum(1 for r in ordered if r.gate_passed) / n
    final_eps = ordered[-1].epsilon

    return {
        "total_rounds": total_rounds,
        "valid_rounds": n,
        "gate_pass_rate": round(gate_rate, 3),
        "accuracy_trend": trend,
        "best_accuracy": round(max(accs), 4),
        "worst_accuracy": round(min(accs), 4),
        "final_accuracy": round(ordered[-1].global_accuracy, 4),
        "final_epsilon": round(final_eps, 3),
        "budget_exhausted": bool(final_eps >= config.DP_EPSILON_BUDGET),
        "region_participation": _region_participation(ordered),
    }


def process_fleet(summaries: list, fl_server) -> dict:
    """Run cloud processing and return the dashboard payload."""
    session_id = "sim-" + datetime.now().strftime("%Y%m%d-%H%M%S")

    # 0. Reject malformed input loudly, filter corrupt rounds silently.
    _validate_fl_input(summaries, fl_server)
    valid_rounds = [r for r in fl_server.history if _is_valid_round(r)]
    round_metrics = _aggregate_round_metrics(valid_rounds, len(fl_server.history))

    # 1. Group-split relational graph (user-uploaded events only).
    split_events = []
    for s in summaries:
        for ev in s.split_events:
            split_events.append({
                "device_id": s.device_id,
                "peer": ev["peer"],
                "amount": ev["amount"],
                "ts": ev["ts"],
            })
    g = graph.build_graph(split_events)
    graph_features = graph.repayment_features(g)

    # 2. Knowledge distillation: global teacher -> mobile student. The teacher
    #    is the last valid round's global model; creation_round is 0 when no
    #    valid rounds exist.
    creation_round = valid_rounds[-1].round if valid_rounds else 0
    _student, distill_report, model_pkg = distill(
        fl_server.global_model, creation_round=creation_round
    )

    # 3. Assemble insights (valid rounds only — corrupt rounds never reach
    #    the dashboard or the DB).
    payload = insights.build_insights(
        summaries, valid_rounds, graph_features, distill_report, round_metrics
    )
    payload["session_id"] = session_id
    payload["model_version"] = config.MODEL_VERSION
    payload["round_metrics"] = round_metrics
    # Full distilled model package (weights included) — stored in the DB for a
    # future model-download endpoint; not required by the DB schema validator.
    payload["model_package_data"] = package_to_dict(model_pkg)

    # 3b. Population-level behavioural data science & evaluation gates
    cum_eps = valid_rounds[-1].epsilon if valid_rounds else 0.0
    payload["behavioural_statistics"] = statistics.build_behavioural_statistics(
        summaries, cumulative_eps=cum_eps
    )
    payload["evaluation_gates"] = statistics.build_evaluation_gates(
        valid_rounds, distill_report, summaries
    )

    # 4. Persist to cloud DB (validated — a bad snapshot raises, loudly).
    db = CloudDB(config.CLOUD_DB_PATH)
    try:
        snap_id = db.save_snapshot(payload)
        if split_events:
            db.save_split_events(split_events)
    finally:
        db.close()
    print(f"   snapshot #{snap_id} saved (session {session_id})")

    # 5. Also drop a JSON the dashboard can read without a DB round-trip.
    #    sort_keys=True keeps the file byte-deterministic for the same input.
    #    The full weight matrix (~6 KB) is deliberately excluded from the
    #    dashboard file — it stays in the DB snapshot / ModelPackage object
    #    for a future model-download endpoint.
    dashboard_payload = {k: v for k, v in payload.items()
                         if k != "model_package_data"}
    with open(config.DASHBOARD_DATA_PATH, "w", encoding="utf-8") as fh:
        json.dump(dashboard_payload, fh, indent=2, sort_keys=True)

    return payload


def load_mock(path: str | None = None):
    """Load artifacts/mock_fl_output.json back into the live objects the real
    pipeline passes to process_fleet (summaries + fl_server).

    Lets the cloud pipeline and dashboard be exercised without running
    `py simulate.py`:

        py -c "from cloud.aggregator import load_mock, process_fleet; \
               process_fleet(*load_mock())"
    """
    from edge.device import CloudSummary
    from federated.model import SoftmaxClassifier
    from federated.server import RoundReport

    path = path or os.path.join(config.ROOT_DIR, "artifacts", "mock_fl_output.json")
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)

    summaries = [CloudSummary(**s) for s in data["device_summaries"]]

    history = [
        RoundReport(
            round=r["round"],
            participants=r["participants"],
            regions=r["regions"],
            global_accuracy=r["accuracy"],
            epsilon=r["epsilon"],
            delta=config.DP_DELTA,
            gate_passed=r["gate_passed"],
            notes="accuracy gate met" if r["gate_passed"] else "below accuracy target",
            updates=r["updates"],
        )
        for r in data["round_history"]
    ]

    fl_server = SimpleNamespace(
        global_model=SoftmaxClassifier(seed=config.RANDOM_SEED),
        history=history,
    )
    return summaries, fl_server
