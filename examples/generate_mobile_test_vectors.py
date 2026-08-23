"""Generate exact mobile-parity fixtures from the Python reference code."""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import config
from edge.features import FEATURE_DIM, batch_features
from federated.model import SoftmaxClassifier


def main() -> None:
    rows = [
        {
            "amount": 263.21,
            "vendor": "KFC",
            "channel": "UPI",
            "ts": datetime(2026, 3, 19, 9, 31),
            "is_credit": False,
        },
        {
            "amount": 12850.00,
            "vendor": "House Rent",
            "channel": "NETBANKING",
            "ts": datetime(2026, 3, 1, 8, 0),
            "is_credit": False,
        },
        {
            "amount": 42000.00,
            "vendor": "Employer Payroll",
            "channel": "NETBANKING",
            "ts": datetime(2026, 3, 31, 10, 15),
            "is_credit": True,
        },
    ]
    X = batch_features(rows)
    model = SoftmaxClassifier(seed=config.RANDOM_SEED)

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "contract": {
            "feature_dim": FEATURE_DIM,
            "n_classes": config.N_CLASSES,
            "params_len": model.n_params,
            "vendor_hash_dim": config.VENDOR_HASH_DIM,
            "channels": config.CHANNELS,
            "categories": config.CATEGORIES,
            "dp_clip_norm": config.DP_CLIP_NORM,
            "dp_noise_multiplier": config.DP_NOISE_MULTIPLIER,
            "dp_delta": config.DP_DELTA,
            "dp_mode": config.DP_MODE,
        },
        "transactions": [
            {
                **row,
                "ts": row["ts"].isoformat(timespec="minutes"),
                "feature_vector": [round(float(value), 10) for value in X[idx]],
            }
            for idx, row in enumerate(rows)
        ],
        "sample_summary": {
            "device_id": "phone-a",
            "region": "Bengaluru",
            "category_totals": {"Food": 263.21, "Rent": 12850.0},
            "hour_histogram": [0.0] * 24,
            "dow_histogram": [0.0] * 7,
            "n_transactions": 3,
            "total_spend": 13113.21,
            "total_income": 42000.0,
            "anomaly_count": 0,
            "recurring_monthly": 12850.0,
            "forecast_next_30d": 13113.21,
            "split_events": [],
            "vendor_totals": {"House Rent": 12850.0, "KFC": 263.21},
            "vendor_counts": {"House Rent": 1, "KFC": 1, "Employer Payroll": 1},
            "channel_totals": {"UPI": 263.21, "NETBANKING": 12850.0},
            "amount_stats": {
                "mean": 6556.61,
                "median": 6556.61,
                "std": 6293.39,
                "min": 263.21,
                "max": 12850.0,
                "p25": 3409.91,
                "p75": 9703.3,
                "p90": 11591.32,
                "p95": 12220.66,
            },
            "dom_histogram": [0.0] * 31,
            "weekend_ratio": 0.0,
            "inter_txn_gap_days": {"mean_days": 0.0, "median_days": 0.0},
            "savings_rate": 0.6878,
            "forecast_mape": 0.0,
            "anomaly_auc": None,
            "n_unique_vendors": 3,
            "n_unique_categories": 2,
        },
    }
    payload["sample_summary"]["hour_histogram"][9] = 263.21
    payload["sample_summary"]["hour_histogram"][8] = 12850.0
    payload["sample_summary"]["dow_histogram"][0] = 12850.0
    payload["sample_summary"]["dow_histogram"][3] = 263.21
    payload["sample_summary"]["dom_histogram"][0] = 12850.0
    payload["sample_summary"]["dom_histogram"][18] = 263.21

    with open(config.ARTIFACT_DIR + "/mobile_test_vectors.json", "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)

    print("Wrote artifacts/mobile_test_vectors.json")


if __name__ == "__main__":
    main()