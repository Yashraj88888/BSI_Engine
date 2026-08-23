"""Graph analytics unit tests — run with: py tests/test_graph.py

Plain functions, no test framework. Hand-built edge lists only — no mock file,
no DB, no simulate run.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cloud.graph import build_graph, repayment_features  # noqa: E402

GROUP_SPLIT_KEYS = {
    "n_groups", "avg_group_size", "largest_group_size",
    "multi_payer_ratio", "intra_group_reciprocity",
}


def _event(payer: str, peer: str, amount: float = 100.0,
           ts: str = "2026-08-01T12:00:00") -> dict:
    return {"device_id": payer, "peer": peer, "amount": amount, "ts": ts}


# --------------------------------------------------------------------------- #
# Test 1 — empty graph: everything zero, group_split present
# --------------------------------------------------------------------------- #
def test_empty_graph():
    features = repayment_features(build_graph([]))

    assert features["participants"] == 0
    assert features["split_events"] == 0
    assert features["total_volume"] == 0.0
    assert features["reciprocity"] == 0.0
    assert features["top_settlers"] == []
    gs = features["group_split"]
    assert gs["n_groups"] == 0
    assert gs["avg_group_size"] == 0.0
    assert gs["largest_group_size"] == 0


# --------------------------------------------------------------------------- #
# Test 2 — a plain pair is NOT a group; reciprocity still works
# --------------------------------------------------------------------------- #
def test_pairwise_only_no_groups():
    events = [_event("A", "B", 100.0), _event("B", "A", 100.0)]
    features = repayment_features(build_graph(events))

    assert features["group_split"]["n_groups"] == 0
    assert features["reciprocity"] == 1.0
    assert features["participants"] == 2


# --------------------------------------------------------------------------- #
# Test 3 — one 3-node group detected
# --------------------------------------------------------------------------- #
def test_one_group_detected():
    events = [_event("A", "B"), _event("A", "C"), _event("B", "C")]
    features = repayment_features(build_graph(events))

    gs = features["group_split"]
    assert gs["n_groups"] == 1
    assert gs["avg_group_size"] == 3.0
    assert gs["largest_group_size"] == 3
    assert gs["multi_payer_ratio"] == 1.0  # A and B both paid into the group
    assert features["participants"] == 3


# --------------------------------------------------------------------------- #
# Test 4 — two groups plus an excluded pair
# --------------------------------------------------------------------------- #
def test_two_groups_detected():
    events = [
        _event("A", "B"), _event("A", "C"), _event("B", "C"),
        _event("D", "E"), _event("D", "F"), _event("E", "F"),
        _event("X", "Y"),  # 2-node pair: NOT a group
    ]
    features = repayment_features(build_graph(events))

    gs = features["group_split"]
    assert gs["n_groups"] == 2
    assert gs["avg_group_size"] == 3.0
    assert gs["largest_group_size"] == 3
    assert features["participants"] == 8
    assert features["split_events"] == 7


# --------------------------------------------------------------------------- #
# Test 5 — all members paying yields multi_payer_ratio 1.0 + inner reciprocity
# --------------------------------------------------------------------------- #
def test_multi_payer_group():
    events = [_event("A", "B"), _event("A", "C"),
              _event("B", "C"), _event("C", "A")]
    features = repayment_features(build_graph(events))

    gs = features["group_split"]
    assert gs["n_groups"] == 1
    assert gs["multi_payer_ratio"] == 1.0
    assert gs["intra_group_reciprocity"] > 0.0


# --------------------------------------------------------------------------- #
# Test 6 — privacy boundary: no membership, no per-group rows, no node names
# --------------------------------------------------------------------------- #
def test_privacy_boundary():
    events = [
        _event("A", "B"), _event("A", "C"), _event("B", "C"),
        _event("D", "E"), _event("D", "F"), _event("E", "F"),
        _event("X", "Y"),
    ]
    features = repayment_features(build_graph(events))
    gs = features["group_split"]

    # The group block is exactly the 5 numeric aggregates — no lists, no dicts.
    assert set(gs.keys()) == GROUP_SPLIT_KEYS
    assert all(isinstance(v, (int, float)) for v in gs.values())

    # No member names, membership lists or per-group amounts in the group
    # block. (top_settlers is a pre-existing aggregate that legitimately names
    # devices — the privacy boundary applies to group-related output.)
    serialized = json.dumps(gs)
    for node in ("A", "B", "C", "D", "E", "F", "X", "Y"):
        assert node not in serialized, f"privacy leak: node {node!r} in output"
    assert "members" not in serialized


def main():
    tests = [
        test_empty_graph,
        test_pairwise_only_no_groups,
        test_one_group_detected,
        test_two_groups_detected,
        test_multi_payer_group,
        test_privacy_boundary,
    ]
    for test in tests:
        test()
        print(f"PASS  {test.__name__}")
    print(f"\nAll {len(tests)} tests passed")


if __name__ == "__main__":
    main()