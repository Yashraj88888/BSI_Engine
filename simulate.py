"""End-to-end simulation of the BSI federated pipeline.

Runs every stage of Pipeline.pdf across a simulated fleet of Android phones:

  1. Generate synthetic transactions per device (data/generate.py).
  2. EDGE: each device parses SMS, stores encrypted, runs on-device models.
  3. FEDERATED: server samples clients, dispatches weights, aggregates clipped
     deltas under SecAgg+ + central DP, applies the evaluation gate.
  4. CLOUD: build the group-split graph, distil the global model to a student,
     assemble region/time/category insights, persist a dashboard snapshot.

Run:  py simulate.py
Then: py -m dashboard.app   (open http://127.0.0.1:5000)
"""
from __future__ import annotations

import sys

import numpy as np

# Make console output robust to Windows code pages / redirection.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

import config
from cloud.aggregator import process_fleet
from data.generate import generate_fleet
from edge.device import EdgeDevice
from federated.client import FLClient
from federated.server import FLServer


def _split(X: np.ndarray, y: np.ndarray, val_frac: float, seed: int):
    n = X.shape[0]
    if n < 5:
        return X, y, X[:0], y[:0]
    rng = np.random.default_rng(seed)
    idx = rng.permutation(n)
    n_val = max(1, int(n * val_frac))
    val, tr = idx[:n_val], idx[n_val:]
    return X[tr], y[tr], X[val], y[val]


def run(n_devices: int | None = None, rounds: int = config.FL_ROUNDS) -> dict:
    n_devices = n_devices or config.N_DEVICES
    print(f"[1/4] Generating synthetic fleet ({n_devices} devices)...")
    fleet = generate_fleet(n_devices)

    print("[2/4] EDGE: parsing, encrypting, on-device models...")
    devices: dict[str, EdgeDevice] = {}
    clients: dict[str, FLClient] = {}
    client_region: dict[str, str] = {}
    val_X_parts, val_y_parts = [], []

    for i, (dev_id, txns) in enumerate(fleet.items()):
        region = txns[0].region if txns else config.REGIONS[0]
        dev = EdgeDevice(device_id=dev_id, region=region)
        dev.ingest(txns)
        devices[dev_id] = dev

        X, y = dev.training_tensors()
        Xtr, ytr, Xval, yval = _split(X, y, 0.15, seed=config.RANDOM_SEED + i)
        clients[dev_id] = FLClient(dev_id, Xtr, ytr)
        client_region[dev_id] = region
        if Xval.shape[0] > 0:
            val_X_parts.append(Xval)
            val_y_parts.append(yval)

    X_val = np.vstack(val_X_parts)
    y_val = np.concatenate(val_y_parts)

    print(f"[3/4] FEDERATED: {rounds} rounds, {config.CLIENTS_PER_ROUND} "
          f"clients/round, SecAgg+={config.SECURE_AGG_ENABLED}, "
          f"central DP sigma={config.DP_NOISE_MULTIPLIER}...")
    server = FLServer(clients=clients, client_region=client_region,
                      X_val=X_val, y_val=y_val)
    for report in server.train(rounds):
        bar = "#" * int(report.global_accuracy * 30)
        print(f"   round {report.round:2d} | acc={report.global_accuracy:6.3f} "
              f"| eps={report.epsilon:6.3f} | {'PASS' if report.gate_passed else 'wait'} "
              f"| {bar}")

    print("[4/4] CLOUD: graph + distillation + insights...")
    summaries = [devices[d].cloud_summary() for d in devices]
    payload = process_fleet(summaries, server)

    _print_summary(payload)
    for d in devices.values():
        d.close()
    return payload


def _print_summary(p: dict) -> None:
    f = p["fleet"]
    fed = p["federated"]
    dist = p["model_package"]
    print("\n" + "=" * 60)
    print("  BSI PIPELINE COMPLETE")
    print("=" * 60)
    print(f"  Devices                : {f['devices']}")
    print(f"  Fleet spend / income   : Rs {f['total_spend']:,.0f} / "
          f"Rs {f['total_income']:,.0f}")
    print(f"  Anomalies flagged      : {f['anomalies_flagged']}")
    print(f"  Forecast next 30d      : Rs {f['forecast_next_30d']:,.0f}")
    print(f"  Final model accuracy   : {fed['final_accuracy']:.3f} "
          f"(target {fed['accuracy_target']})")
    print(f"  Privacy budget (eps)   : {fed['cumulative_epsilon']} "
          f"@ delta={fed['delta']}")
    print(f"  Student latency        : {dist['inference_ms']} ms "
          f"(budget {dist['latency_budget_ms']} ms) "
          f"-> {'OK' if dist['meets_latency_budget'] else 'OVER'}")
    print(f"  Group-split volume     : Rs {p['graph_metrics']['total_volume']:,.0f} "
          f"across {p['graph_metrics']['split_events']} events")
    print(f"\n  Dashboard data written : {config.DASHBOARD_DATA_PATH}")
    print("  Launch dashboard       : py -m dashboard.app")
    print("=" * 60)


if __name__ == "__main__":
    run()
