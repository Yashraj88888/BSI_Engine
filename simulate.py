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

import json
import sys

import numpy as np

# Make console output robust to Windows code pages / redirection.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

import config
from cloud.aggregator import process_fleet
from cloud.reference import build_raw_reference
from data.generate import generate_fleet
from edge.device import EdgeDevice
from federated.client import FLClient
from federated.server import FLServer, local_only_baseline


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
    print(f"[1/5] Generating synthetic fleet ({n_devices} devices)...")
    fleet = generate_fleet(n_devices)
    raw_reference = build_raw_reference(fleet, sample_device_ids=list(fleet.keys())[:3])

    print("[2/5] EDGE: parsing, encrypting, on-device models...")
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
        # Xval/yval stay attached to this client for federated evaluation
        # (server round-9 gate scores the model here, on-device, and gets
        # back only accuracy + a confusion matrix — never the features).
        clients[dev_id] = FLClient(dev_id, Xtr, ytr, Xval, yval)
        client_region[dev_id] = region
        if Xval.shape[0] > 0:
            val_X_parts.append(Xval)
            val_y_parts.append(yval)

    # This pooled X_val/y_val is used ONLY by the local-only baseline below —
    # a demo-only A/B comparison that needs one common yardstick. The
    # production federated round never centralises validation data (see
    # FLServer._federated_evaluate in federated/server.py).
    X_val = np.vstack(val_X_parts)
    y_val = np.concatenate(val_y_parts)

    print(f"[3/5] BASELINE: training each device ALONE (no federation), same "
          f"compute budget ({rounds * config.LOCAL_EPOCHS} local epochs/device)...")
    baseline = local_only_baseline(
        clients, X_val, y_val, epochs=rounds * config.LOCAL_EPOCHS,
        seed=config.RANDOM_SEED,
    )
    print(f"   local-only accuracy: mean={baseline['mean_accuracy']:.3f} "
          f"min={baseline['min_accuracy']:.3f} max={baseline['max_accuracy']:.3f} "
          f"(no collaboration, no cloud, no dashboard)")

    print(f"[4/5] FEDERATED: {rounds} rounds, {config.CLIENTS_PER_ROUND} "
          f"clients/round, SecAgg+={config.SECURE_AGG_ENABLED}, "
          f"DP_MODE={config.DP_MODE}, noise sigma={config.DP_NOISE_MULTIPLIER}...")
    server = FLServer(clients=clients, client_region=client_region)
    for report in server.train(rounds):
        bar = "#" * int(report.global_accuracy * 30)
        print(f"   round {report.round:2d} | acc={report.global_accuracy:6.3f} "
              f"| f1={report.macro_f1:5.3f} | eps={report.epsilon:6.3f} "
              f"| {'PASS' if report.gate_passed else 'wait'} | {bar}")

    print("[5/5] CLOUD: graph + distillation + insights + comparison artifact...")
    summaries = [devices[d].cloud_summary() for d in devices]
    try:
        with open(config.MOBILE_SUMMARIES_PATH, "w", encoding="utf-8") as fh:
            json.dump([s.__dict__ for s in summaries], fh, indent=2, sort_keys=True)
    except Exception:
        pass
    payload = process_fleet(summaries, server)

    _write_comparison(raw_reference, payload, baseline)
    _print_summary(payload, baseline)
    for d in devices.values():
        d.close()
    return payload


def _write_comparison(raw_reference: dict, payload: dict, baseline: dict) -> None:
    """Persist the demo comparison artifact: original (ground-truth) data next
    to the dashboard's aggregated output, plus the local-vs-federated
    evaluation matrix. Read by dashboard/app.py's `/compare` page."""
    fed = payload["federated"]
    federated_final = fed["final_accuracy"]
    comparison = {
        "generated_at": payload["generated_at"],
        "raw": raw_reference,
        "dashboard": {
            "fleet": payload["fleet"],
            "category_breakdown": payload["category_breakdown"],
            "regions": payload["regions"],
            "time_of_day": payload["time_of_day"],
            "day_of_week": payload["day_of_week"],
        },
        "evaluation": {
            "local_only": baseline,
            "federated": {
                "final_accuracy": federated_final,
                "accuracy_target": fed["accuracy_target"],
                "rounds": fed["rounds"],
            },
            "improvement_pp": round(
                (federated_final - baseline["mean_accuracy"]) * 100, 2
            ),
            "privacy": {
                "epsilon": fed["cumulative_epsilon"],
                "delta": fed["delta"],
                "secure_aggregation": fed["secure_aggregation"],
                "noise_multiplier": fed["noise_multiplier"],
            },
            "gate_passed": federated_final >= fed["accuracy_target"],
        },
    }
    with open(config.COMPARISON_DATA_PATH, "w", encoding="utf-8") as fh:
        json.dump(comparison, fh, indent=2)


def _print_summary(p: dict, baseline: dict) -> None:
    f = p["fleet"]
    fed = p["federated"]
    model_pkg = p["model_package"]
    fleet_summary = p.get("fleet_summary", {})
    round_metrics = p.get("round_metrics", {})
    graph_metrics = p.get("graph_metrics", {})
    print("\n" + "=" * 60)
    print("  BSI PIPELINE COMPLETE")
    print("=" * 60)
    print(f"  Devices                : {f['devices']}")
    print(f"  Fleet spend / income   : Rs {f['total_spend']:,.0f} / "
          f"Rs {f['total_income']:,.0f}")
    print(f"  Anomalies flagged      : {f['anomalies_flagged']}")
    print(f"  Forecast next 30d      : Rs {f['forecast_next_30d']:,.0f}")
    print(f"  Local-only accuracy    : {baseline['mean_accuracy']:.3f} "
          f"(avg across {baseline['n_devices']} devices training alone)")
    print(f"  Federated accuracy     : {fed['final_accuracy']:.3f} "
          f"(target {fed['accuracy_target']}) "
          f"-> +{(fed['final_accuracy']-baseline['mean_accuracy'])*100:.1f} pp from federation")
    print(f"  Privacy budget (eps)   : {fed['cumulative_epsilon']} "
        f"@ delta={fed['delta']}  [DP_MODE={config.DP_MODE}]")
    print(f"  Model version          : {model_pkg['model_version']}")
    print(f"  Teacher/student agree  : {model_pkg['student_teacher_agreement']*100:.1f}%")
    print(f"  Distilled latency      : {model_pkg['inference_ms']} ms "
        f"(budget {model_pkg['latency_budget_ms']} ms) "
        f"-> {'OK' if model_pkg['meets_latency_budget'] else 'OVER'}")
    print(f"  Fleet summary          : trend={fleet_summary.get('accuracy_trend', 'stable')} "
        f"budget={fleet_summary.get('budget_health', 'healthy')} "
        f"gate_rate={fleet_summary.get('gate_pass_rate', 0.0)}")
    print(f"  Graph volume           : Rs {graph_metrics.get('total_volume', 0.0):,.0f} "
        f"across {graph_metrics.get('split_events', 0)} events")
    if round_metrics:
      print(f"  Round metrics          : valid={round_metrics.get('valid_rounds', 0)}/"
          f"{round_metrics.get('total_rounds', 0)} "
          f"final_acc={round_metrics.get('final_accuracy', 0.0)} "
          f"final_eps={round_metrics.get('final_epsilon', 0.0)}")
    print(f"\n  Dashboard data written : {config.DASHBOARD_DATA_PATH}")
    print(f"  Comparison data written: {config.COMPARISON_DATA_PATH}")
    print("  Launch dashboard       : py -m dashboard.app")
    print(f"  Dashboard              : http://127.0.0.1:{config.DASHBOARD_PORT}")
    print(f"  Compare page           : http://127.0.0.1:{config.DASHBOARD_PORT}/compare")
    print(f"  Analytics page         : http://127.0.0.1:{config.DASHBOARD_PORT}/analytics")
    print("=" * 60)


if __name__ == "__main__":
    run()

