"""Group-split relational graph + repayment/settlement features.

Technologies.pdf choice: "Neo4j + NetworkX". We build the relational graph with
NetworkX (prototype-friendly, no infra) and compute the repayment/settlement
features the pipeline calls for. The same edge list drops straight into Neo4j /
a PyG Graph Neural Network for scale.

Only user-uploaded split events feed this path — consistent with Pipeline.pdf:
"This path only ever sees user uploaded data."
"""
from __future__ import annotations

import hashlib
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


def _detect_groups(g: nx.MultiDiGraph) -> list[set[str]]:
    """Weakly-connected components with 3+ nodes — the 'group splits'.

    Direction is ignored (drop A->B / B->A), so a dinner party where A paid B
    and C, and B later paid D, is one group even though A and D never directly
    transacted. 2-node components are ordinary pairwise payments — the
    reciprocity metric already covers those — so only 3+ node components
    qualify as groups.
    """
    return [comp for comp in nx.weakly_connected_components(g) if len(comp) >= 3]


def _group_split_metrics(g: nx.MultiDiGraph,
                         groups: list[set[str]]) -> dict:
    """Population-level group metrics. Fleet-wide aggregates only — never any
    per-group member list, transaction list or amount total (privacy boundary:
    only counts and ratios cross this function's return)."""
    if not groups:
        return {
            "n_groups": 0,
            "avg_group_size": 0.0,
            "largest_group_size": 0,
            "multi_payer_ratio": 0.0,
            "intra_group_reciprocity": 0.0,
        }

    sizes = [len(c) for c in groups]

    # multi_payer: more than one node in the group paid into it (outgoing edge
    # to another member). intra_group_reciprocity: mean over groups of the
    # pairwise reciprocity rate restricted to that group's members.
    multi_payer = 0
    group_reciprocities: list[float] = []
    for comp in groups:
        nodes = set(comp)
        edges_inside = [(u, v) for u, v in g.edges() if u in nodes and v in nodes]
        payers = {u for u, _v in edges_inside}
        if len(payers) > 1:
            multi_payer += 1

        pairs = set(edges_inside)
        settled = sum(1 for (u, v) in pairs if (v, u) in pairs)
        group_reciprocities.append(settled / len(pairs) if pairs else 0.0)

    return {
        "n_groups": len(groups),
        "avg_group_size": round(sum(sizes) / len(sizes), 1),
        "largest_group_size": max(sizes),
        "multi_payer_ratio": round(multi_payer / len(groups), 3),
        "intra_group_reciprocity": round(
            sum(group_reciprocities) / len(group_reciprocities), 3),
    }


def _detect_debt_cycles(g: nx.MultiDiGraph) -> dict:
    """Detect directed debt cycles (A -> B -> C -> A) and calculate netting potential.

    In group split networks, circular debts can be cleared simultaneously via
    multilateral debt netting without requiring intermediate liquidity.
    """
    if g.number_of_nodes() < 2 or g.number_of_edges() < 2:
        return {"n_cycles": 0, "netting_potential": 0.0, "cycles": []}

    g_simple = nx.DiGraph()
    for u, v, d in g.edges(data=True):
        amt = float(d.get("amount", 0.0))
        if g_simple.has_edge(u, v):
            g_simple[u][v]["weight"] += amt
        else:
            g_simple.add_edge(u, v, weight=amt)

    cycle_rows = []
    total_netting = 0.0
    try:
        for cycle in nx.simple_cycles(g_simple):
            if len(cycle) < 2:
                continue
            weights = [
                g_simple[cycle[i]][cycle[(i + 1) % len(cycle)]].get("weight", 0.0)
                for i in range(len(cycle))
            ]
            bottleneck = min(weights) if weights else 0.0
            total_netting += bottleneck
            hashed_nodes = [hashlib.sha256(n.encode()).hexdigest()[:8] for n in cycle]
            cycle_rows.append({
                "length": len(cycle),
                "nettable_amount": round(bottleneck, 2),
                "nodes": hashed_nodes,
            })
            if len(cycle_rows) >= 20:
                break
    except Exception:
        pass

    cycle_rows.sort(key=lambda c: (-c["nettable_amount"], -c["length"], c["nodes"]))

    return {
        "n_cycles": len(cycle_rows),
        "netting_potential": round(total_netting, 2),
        "cycles": cycle_rows[:10],
    }


def _centrality_hubs(g: nx.MultiDiGraph) -> list[dict]:
    """Identify key settlement intermediaries and super-payers via betweenness centrality."""
    if g.number_of_nodes() == 0:
        return []

    g_simple = nx.DiGraph()
    for u, v in g.edges():
        g_simple.add_edge(u, v)

    try:
        betweenness = nx.betweenness_centrality(g_simple)
    except Exception:
        betweenness = {n: 0.0 for n in g.nodes()}

    nodes_sorted = sorted(
        g.nodes(),
        key=lambda n: (-betweenness.get(n, 0.0), -g.degree(n), str(n))
    )[:5]

    hubs = []
    for n in nodes_sorted:
        hubs.append({
            "device": hashlib.sha256(n.encode()).hexdigest()[:8],
            "betweenness_centrality": round(float(betweenness.get(n, 0.0)), 4),
            "in_degree": int(g.in_degree(n)),
            "out_degree": int(g.out_degree(n)),
            "total_degree": int(g.degree(n)),
        })
    return hubs


def _export_network_canvas(g: nx.MultiDiGraph, cycle_nodes_set: set[str]) -> dict:
    """Deterministic node-link topology for interactive HTML5 force-directed graph."""
    if g.number_of_nodes() == 0:
        return {"nodes": [], "edges": []}

    # Select top 35 active nodes by degree to keep visualization responsive
    ranked_nodes = sorted(
        g.nodes(),
        key=lambda n: (-g.degree(n), str(n))
    )[:35]
    node_set = set(ranked_nodes)

    outflow: dict[str, float] = {}
    for u, _v, d in g.edges(data=True):
        outflow[u] = outflow.get(u, 0.0) + float(d.get("amount", 0.0))

    nodes = []
    for n in sorted(node_set, key=lambda x: str(x)):
        h = hashlib.sha256(n.encode()).hexdigest()[:8]
        nodes.append({
            "id": h,
            "label": f"Dev {h[:4]}",
            "in_degree": int(g.in_degree(n)),
            "out_degree": int(g.out_degree(n)),
            "settled_amount": round(outflow.get(n, 0.0), 2),
            "in_cycle": h in cycle_nodes_set,
        })

    # Aggregated edges between selected nodes
    edge_map: dict[tuple[str, str], float] = {}
    for u, v, d in g.edges(data=True):
        if u in node_set and v in node_set:
            hu = hashlib.sha256(u.encode()).hexdigest()[:8]
            hv = hashlib.sha256(v.encode()).hexdigest()[:8]
            edge_map[(hu, hv)] = edge_map.get((hu, hv), 0.0) + float(d.get("amount", 0.0))

    edges = []
    for (hu, hv), amt in sorted(edge_map.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        edges.append({
            "source": hu,
            "target": hv,
            "amount": round(amt, 2),
            "in_cycle": hu in cycle_nodes_set and hv in cycle_nodes_set,
        })

    return {"nodes": nodes, "edges": edges}


def repayment_features(g: nx.MultiDiGraph) -> dict:
    """Population-level repayment/settlement metrics (aggregate, non-identifying
    at the individual level in the dashboard)."""
    if g.number_of_edges() == 0:
        return {
            "participants": 0, "split_events": 0, "total_volume": 0.0,
            "reciprocity": 0.0, "avg_settlement_days": 0.0,
            "top_settlers": [], "unsettled_ratio": 0.0,
            "group_split": _group_split_metrics(g, []),
            "debt_cycles": {"n_cycles": 0, "netting_potential": 0.0, "cycles": []},
            "centrality_hubs": [],
            "network_canvas": {"nodes": [], "edges": []},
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
    top = sorted(outflow.items(), key=lambda kv: (-kv[1], kv[0]))[:5]

    cycles_data = _detect_debt_cycles(g)
    cycle_nodes = set()
    for c in cycles_data["cycles"]:
        cycle_nodes.update(c["nodes"])

    hubs = _centrality_hubs(g)
    canvas = _export_network_canvas(g, cycle_nodes)

    return {
        "participants": g.number_of_nodes(),
        "split_events": g.number_of_edges(),
        "total_volume": round(total_volume, 2),
        "reciprocity": round(reciprocity, 3),
        "avg_settlement_days": round(avg_delay, 1),
        "top_settlers": [{"device": hashlib.sha256(k.encode()).hexdigest()[:8], "settled_amount": round(v, 2)}
                         for k, v in top],
        "unsettled_ratio": round(unsettled / n_pairs, 3) if n_pairs else 0.0,
        "group_split": _group_split_metrics(g, _detect_groups(g)),
        "debt_cycles": cycles_data,
        "centrality_hubs": hubs,
        "network_canvas": canvas,
    }

