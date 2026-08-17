"""Cloud aggregator — orchestrates the cloud-side processing (Stages 2-6).

Given the fleet's privacy-safe summaries, the trained federated model and the
round history, it: builds the group-split relational graph, distils the global
model into a mobile student, assembles the dashboard insights and persists a
snapshot to the cloud DB.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from types import SimpleNamespace

import config
from cloud import graph, insights
from cloud.db import CloudDB
from cloud.distill import distill


def process_fleet(summaries: list, fl_server) -> dict:
    """Run cloud processing and return the dashboard payload."""
    session_id = "sim-" + datetime.now().strftime("%Y%m%d-%H%M%S")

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

    # 2. Knowledge distillation: global teacher -> mobile student.
    _student, distill_report = distill(fl_server.global_model)

    # 3. Assemble insights.
    payload = insights.build_insights(
        summaries, fl_server.history, graph_features, distill_report
    )
    payload["session_id"] = session_id
    payload["model_version"] = config.MODEL_VERSION

    # 4. Persist to cloud DB (validated — a bad snapshot raises, loudly).
    db = CloudDB()
    snap_id = db.save_snapshot(payload)
    if split_events:
        db.save_split_events(split_events)
    db.close()
    print(f"   snapshot #{snap_id} saved (session {session_id})")

    # 5. Also drop a JSON the dashboard can read without a DB round-trip.
    with open(config.DASHBOARD_DATA_PATH, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)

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
