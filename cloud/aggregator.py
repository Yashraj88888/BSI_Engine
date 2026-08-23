"""Cloud aggregator — orchestrates the cloud-side processing (Stages 2-6).

Given the fleet's privacy-safe summaries, the trained federated model and the
round history, it: builds the group-split relational graph, distils the global
model into a mobile student, assembles the dashboard insights and persists a
snapshot to the cloud DB.
"""
from __future__ import annotations

import config
from cloud import graph, insights, statistics
from cloud.db import CloudDB
from cloud.distill import distill


def process_fleet(summaries: list, fl_server) -> dict:
    """Run cloud processing and return the dashboard payload."""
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

    # 3. Behavioural statistics: amount/vendor/timing/frequency/category
    #    analysis, cohorts, correlations, inequality, gates.
    behavioural_stats = statistics.build_behavioural_statistics(summaries)

    # 4. Assemble insights.
    payload = insights.build_insights(
        summaries, fl_server.history, graph_features, distill_report,
        behavioural_stats,
    )

    # 5. Persist to cloud DB.
    db = CloudDB()
    db.save_snapshot(payload)
    if split_events:
        db.save_split_events(split_events)
    db.close()

    # 6. Also drop a JSON the dashboard can read without a DB round-trip.
    import json
    with open(config.DASHBOARD_DATA_PATH, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)

    return payload
