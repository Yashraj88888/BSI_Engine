"""Group-split relational graph + repayment/settlement features.

Technologies.pdf choice: "Neo4j + NetworkX". We build the relational graph with
NetworkX (prototype-friendly, no infra) and compute the repayment/settlement
features the pipeline calls for. The same edge list drops straight into Neo4j /
a PyG Graph Neural Network for scale.

Only user-uploaded split events feed this path — consistent with Pipeline.pdf:
"This path only ever sees user uploaded data."
"""
from __future__ import annotations

from datetime import datetime

import networkx as nx


def build_graph(split_events: list[dict]) -> nx.MultiDiGraph:
    """Directed multigraph: edge payer -> peer with amount + timestamp."""
    g = nx.MultiDiGraph()
    for ev in split_events:
        payer = ev["device_id"]
        peer = ev["peer"]
        if not peer:
            continue
        g.add_edge(payer, peer, amount=float(ev["amount"]), ts=ev["ts"])
    return g


def _parse_ts(ts) -> datetime | None:
    if isinstance(ts, datetime):
        return ts
    try:
        return datetime.fromisoformat(ts)
    except (ValueError, TypeError):
        return None


def repayment_features(g: nx.MultiDiGraph) -> dict:
    """Population-level repayment/settlement metrics (aggregate, non-identifying
    at the individual level in the dashboard)."""
    if g.number_of_edges() == 0:
        return {
            "participants": 0, "split_events": 0, "total_volume": 0.0,
            "reciprocity": 0.0, "avg_settlement_days": 0.0,
            "top_settlers": [], "unsettled_ratio": 0.0,
        }

    total_volume = sum(d["amount"] for *_e, d in g.edges(data=True))

    # Pairwise nets + settlement (reciprocated) detection.
    pair_flows: dict[tuple[str, str], list[tuple[datetime, float]]] = {}
    for u, v, d in g.edges(data=True):
        pair_flows.setdefault((u, v), []).append((_parse_ts(d["ts"]), d["amount"]))

    settled, unsettled = 0, 0
    delays: list[float] = []
    for (u, v), flows in pair_flows.items():
        back = pair_flows.get((v, u))
        if back:
            settled += 1
            fwd_ts = min((t for t, _ in flows if t), default=None)
            back_ts = min((t for t, _ in back if t), default=None)
            if fwd_ts and back_ts:
                delays.append(abs((back_ts - fwd_ts).days))
        else:
            unsettled += 1

    n_pairs = settled + unsettled
    reciprocity = settled / n_pairs if n_pairs else 0.0
    avg_delay = sum(delays) / len(delays) if delays else 0.0

    # Top settlers = highest total outflow (people who pay the group back).
    outflow: dict[str, float] = {}
    for u, _v, d in g.edges(data=True):
        outflow[u] = outflow.get(u, 0.0) + d["amount"]
    top = sorted(outflow.items(), key=lambda kv: -kv[1])[:5]

    return {
        "participants": g.number_of_nodes(),
        "split_events": g.number_of_edges(),
        "total_volume": round(total_volume, 2),
        "reciprocity": round(reciprocity, 3),
        "avg_settlement_days": round(avg_delay, 1),
        "top_settlers": [{"device": k, "settled_amount": round(v, 2)}
                         for k, v in top],
        "unsettled_ratio": round(unsettled / n_pairs, 3) if n_pairs else 0.0,
    }
