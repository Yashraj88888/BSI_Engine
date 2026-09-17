"""End-to-end 2-phone worked example.

Demonstrates the full BSI data journey on a tiny, inspectable fleet of exactly
two phones whose expense histories live in JSON files:

    examples/phone_a_expenses.json   (Phone A)
    examples/phone_b_expenses.json   (Phone B)

Flow (every arrow is printed so you can watch it happen):

    JSON expense history
        -> ON-DEVICE lightweight model  (parse, categorise, anomalies,
                                          recurring, forecast)
        -> transmit WEIGHTS + BIASES    (clipped, DP-bounded deltas only)
        -> CENTRAL model                (SecAgg+ secure aggregation + central DP)
        -> CLOUD PROCESSING PIPELINE    (relational graph + distillation +
                                          region/time/category insights)
        -> DASHBOARD                    (artifacts/dashboard.json)

Run:  py run_example.py
Then: py -m dashboard.app   ->  http://127.0.0.1:5000
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

# Make console output robust to Windows code pages / redirection (sigma, rupee).
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

import config
from cloud.aggregator import process_fleet
from edge.device import EdgeDevice
from federated.client import FLClient
from federated.server import FLServer

EX_DIR = os.path.join(config.ROOT_DIR, "examples")
PHONES = [
    ("phone-A", "phone_a_expenses.json"),
    ("phone-B", "phone_b_expenses.json"),
]
ROUNDS = 15


def _rule(title: str) -> None:
    print("\n" + "=" * 66)
    print(f"  {title}")
    print("=" * 66)


def _load(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main() -> None:
    # Central DP averages calibrated noise across many clients; with only TWO
    # phones (full participation) that averaging is impossible, so we rely on
    # SecAgg+ for privacy here and switch DP noise off for this illustration.
    # The full privacy budget (epsilon ~ 6 @ >=88% accuracy) is demonstrated by
    # `py simulate.py` over a 100-phone fleet.
    config.SECURE_AGG_ENABLED = True
    config.DP_NOISE_MULTIPLIER = 0.0

    _rule("STEP 1 · ON-DEVICE — each phone reads its own expense JSON")
    devices: dict[str, EdgeDevice] = {}
    clients: dict[str, FLClient] = {}
    region: dict[str, str] = {}

    for dev_id, fname in PHONES:
        records = _load(os.path.join(EX_DIR, fname))
        reg = records[0].get("region", config.REGIONS[0])
        dev = EdgeDevice(device_id=dev_id, region=reg)
        dev.ingest_json(records)          # parsed + encrypted on-device
        devices[dev_id] = dev
        region[dev_id] = reg

        ins = dev.local_insights()
        top = sorted(ins.category_totals.items(), key=lambda kv: -kv[1])[:4]
        print(f"\n  {dev_id}  ({reg})  — {len(dev.transactions)} expenses parsed")
        print(f"    top categories : " +
              ", ".join(f"{c} Rs{int(v):,}" for c, v in top))
        print(f"    recurring bills: " +
              (", ".join(f"{r['vendor']}({r['kind']})"
                         for r in ins.recurring[:4]) or "none"))
        print(f"    anomalies      : {len(ins.anomalies)} flagged"
              + (f" e.g. {ins.anomalies[0]['reason']}" if ins.anomalies else ""))
        print(f"    30d forecast   : Rs {int(ins.forecast_total):,} "
              f"(back-test MAPE {ins.forecast_mape*100:.1f}%)")

        # Build the federated training tensors that stay on the device.
        X, y = dev.training_tensors()
        idx = np.random.default_rng(hash(dev_id) % 2**32).permutation(X.shape[0])
        nv = max(1, int(X.shape[0] * 0.15))
        # Validation split stays attached to this client for federated
        # evaluation — only its accuracy/confusion-matrix ever leave it.
        clients[dev_id] = FLClient(dev_id, X[idx[nv:]], y[idx[nv:]],
                                   X[idx[:nv]], y[idx[:nv]])

    _rule("STEP 2 · FEDERATED — phones send WEIGHTS + BIASES to the central model")
    print(f"  Model on each phone: softmax classifier with "
          f"{clients['phone-A'].X.shape[1]}x{config.N_CLASSES} weights "
          f"+ {config.N_CLASSES} biases.")
    print(f"  Only the (clipped, DP-bounded) weight/bias deltas are transmitted "
          f"— never raw expenses.\n")

    server = FLServer(clients=clients, client_region=region)
    server.train(ROUNDS)

    # Show exactly what each phone transmitted in the final round.
    last = server.history[-1]
    print(f"  Transmitted updates in round {last.round} (central model inbox):")
    print(f"    {'device':9} {'region':10} {'params':>7} {'|W delta|':>10} "
          f"{'|b delta|':>10} {'|update|':>9}")
    for u in last.updates:
        print(f"    {u['device']:9} {u['region']:10} {u['params_sent']:>7} "
              f"{u['weight_delta_l2']:>10.4f} {u['bias_delta_l2']:>10.4f} "
              f"{u['update_l2']:>9.4f}")
    print(f"\n  Central model aggregates these under "
          f"{'SecAgg+ ' if config.SECURE_AGG_ENABLED else ''}"
          f"(no individual update seen in the clear) + central DP noise.")
    print(f"  Global accuracy over rounds:")
    spark = "".join("_.-=+*#@"[min(7, int(r.global_accuracy * 8))]
                    for r in server.history)
    print(f"    [{spark}]  final={last.global_accuracy:.3f}  "
          f"privacy: SecAgg+ on, DP noise off (2-phone illustration)")

    _rule("STEP 3 · CLOUD PIPELINE — graph + distillation + insights")
    summaries = [devices[d].cloud_summary() for d in devices]
    payload = process_fleet(summaries, server)
    gs = payload.get("graph_metrics", payload.get("group_split", {}))
    dist = payload.get("model_package", payload.get("distillation", {}))
    print(f"  Relational graph : {gs['split_events']} group-split events, "
          f"Rs {gs['total_volume']:,.0f} volume, "
          f"reciprocity {gs['reciprocity']*100:.0f}%")
    print(f"  Distilled student: {dist['student_teacher_agreement']*100:.1f}% "
          f"teacher agreement, {dist['inference_ms']} ms/txn "
          f"(budget {dist['latency_budget_ms']} ms)")

    _rule("STEP 4 · DASHBOARD — central output handed to the dashboard")
    f = payload["fleet"]
    print(f"  Fleet spend / income : Rs {f['total_spend']:,.0f} / "
          f"Rs {f['total_income']:,.0f}")
    print(f"  Anomalies flagged    : {f['anomalies_flagged']}")
    print(f"  Snapshot written     : {config.DASHBOARD_DATA_PATH}")
    print(f"\n  View it:  py -m dashboard.app   ->  "
          f"http://127.0.0.1:{config.DASHBOARD_PORT}")
    print("=" * 66)

    for d in devices.values():
        d.close()


if __name__ == "__main__":
    main()
