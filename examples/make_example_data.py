"""Generate the two sample phone expense-history JSON files.

Produces `examples/phone_a_expenses.json` and `examples/phone_b_expenses.json`
— two phones with distinct spending personalities in different regions. Each
record is a plain expense-history entry (with the original bank `sms` string so
the on-device parser path can be demonstrated end-to-end).

Run once:  py examples/make_example_data.py
The two JSON files are the actual test input consumed by `run_example.py`.
"""
from __future__ import annotations

import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.generate import generate_device_transactions

HERE = os.path.dirname(os.path.abspath(__file__))


def _to_record(tx) -> dict:
    return {
        "ts": tx.ts.isoformat(timespec="minutes"),
        "vendor": tx.vendor,
        "amount": round(tx.amount, 2),
        "channel": tx.channel,
        "category": tx.category,
        "region": tx.region,
        "is_credit": tx.category == "Income",
        "is_split": tx.is_split,
        "split_with": tx.split_with,
        "sms": tx.raw_sms,
    }


def _dump(device_index: int, seed: int, out_name: str) -> str:
    rng = random.Random(seed)
    txns = generate_device_transactions(device_index, rng, days=120)
    records = [_to_record(t) for t in txns]
    path = os.path.join(HERE, out_name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(records, fh, indent=2)
    print(f"  {out_name}: {len(records)} expenses ({txns[0].region})")
    return path


if __name__ == "__main__":
    print("Generating sample phone expense histories...")
    _dump(3, 101, "phone_a_expenses.json")
    _dump(7, 202, "phone_b_expenses.json")
    print("Done.")
