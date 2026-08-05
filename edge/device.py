"""Edge device orchestrator — one simulated Android phone.

Wires the on-device pipeline together (Pipeline.pdf Stage 1):
  raw SMS -> parse -> encrypted local store -> on-device models
             (category / anomaly / recurring / forecast) -> app-UI insights

Two things ever leave the device, both privacy-preserving:
  * a *weight delta* during a federated round (edge.features + federated.client),
  * an *aggregated, privacy-safe summary* for the cloud dashboard (never raw
    rows) — plus user-uploaded group-split events for the relational graph.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

import numpy as np

import config
from edge import anomaly, forecast, recurring
from edge.features import batch_features
from edge.parser import parse_sms
from edge.storage import EncryptedStore


@dataclass
class DeviceInsights:
    """What the app shows the user locally, on-device."""
    device_id: str
    region: str
    category_totals: dict[str, float]
    anomalies: list[dict]
    recurring: list[dict]
    forecast_total: float
    forecast_mape: float


@dataclass
class CloudSummary:
    """Aggregated, privacy-safe payload sent to the cloud (never raw rows)."""
    device_id: str
    region: str
    category_totals: dict[str, float]
    hour_histogram: list[float]           # 24-bin spend-by-hour
    dow_histogram: list[float]            # 7-bin spend-by-weekday
    n_transactions: int
    total_spend: float
    total_income: float
    anomaly_count: int
    recurring_monthly: float
    forecast_next_30d: float
    split_events: list[dict]              # user-uploaded {peer, amount, ts}


@dataclass
class EdgeDevice:
    device_id: str
    region: str
    _store: EncryptedStore = field(default=None, repr=False)
    _txns: list[dict] = field(default_factory=list, repr=False)

    def __post_init__(self):
        self._store = EncryptedStore(self.device_id)

    # ---- ingestion -------------------------------------------------------- #
    def ingest(self, raw_transactions: list) -> None:
        """Accept raw Transaction objects, parse their SMS locally, store
        encrypted. Ground-truth category/region/split metadata (in production:
        merchant codes + user corrections) is retained as the training label."""
        records = []
        for tx in raw_transactions:
            parsed = parse_sms(tx.raw_sms)
            rec = {
                "ts": tx.ts,                         # trusted device clock
                "amount": parsed.amount if parsed.ok else tx.amount,
                "vendor": tx.vendor,
                "channel": parsed.channel,
                "is_credit": tx.category == "Income",
                "category": tx.category,             # label
                "region": self.region,
                "is_split": tx.is_split,
                "split_with": tx.split_with,
            }
            records.append(rec)
        self._store.add_many(records)
        self._txns = self._store.all()

    def ingest_json(self, records: list[dict]) -> None:
        """Accept a phone's expense history as structured JSON records and store
        them encrypted on-device.

        Each record may contain: ts (ISO string or datetime), amount, vendor,
        channel, category, is_credit, is_split, split_with. Missing fields are
        inferred (e.g. Income => credit). If a record carries a raw `sms` string
        it is parsed on-device first, mirroring the real ingestion path.
        """
        norm: list[dict] = []
        for r in records:
            if r.get("sms"):
                p = parse_sms(r["sms"])
                amount = p.amount if p.ok else float(r.get("amount", 0.0))
                channel = p.channel
            else:
                amount = float(r.get("amount", 0.0))
                channel = r.get("channel", "UPI")

            ts = r.get("ts")
            if isinstance(ts, str):
                ts = datetime.fromisoformat(ts)
            elif ts is None:
                ts = datetime.now()

            category = r.get("category", "Misc")
            if category not in config.CATEGORY_INDEX:
                category = "Misc"
            is_credit = r.get("is_credit", category == "Income")

            norm.append({
                "ts": ts,
                "amount": amount,
                "vendor": r.get("vendor", "Unknown"),
                "channel": channel if channel in config.CHANNELS else "UPI",
                "is_credit": bool(is_credit),
                "category": category,
                "region": r.get("region", self.region),
                "is_split": bool(r.get("is_split", False)),
                "split_with": r.get("split_with"),
            })
        self._store.add_many(norm)
        self._txns = self._store.all()

    @property
    def transactions(self) -> list[dict]:
        return self._txns

    # ---- federated training tensors (never leave except as weight deltas) -- #
    def training_tensors(self) -> tuple[np.ndarray, np.ndarray]:
        rows = [
            {"amount": t["amount"], "vendor": t["vendor"],
             "channel": t["channel"], "ts": t["ts"],
             "is_credit": t["is_credit"]}
            for t in self._txns
        ]
        X = batch_features(rows)
        y = np.array([config.CATEGORY_INDEX[t["category"]] for t in self._txns])
        return X, y

    # ---- on-device insights for the app UI -------------------------------- #
    def local_insights(self) -> DeviceInsights:
        totals: dict[str, float] = {}
        for t in self._txns:
            if t["is_credit"]:
                continue
            totals[t["category"]] = totals.get(t["category"], 0.0) + t["amount"]

        flags = anomaly.detect(self._txns)
        rec = recurring.detect(self._txns)
        fc = forecast.forecast_spend(self._txns)

        return DeviceInsights(
            device_id=self.device_id,
            region=self.region,
            category_totals=totals,
            anomalies=[{"category": f.category, "amount": f.amount,
                        "reason": f.reason} for f in flags],
            recurring=[{"vendor": r.vendor, "category": r.category,
                        "amount": r.typical_amount, "period_days": r.period_days,
                        "kind": r.kind} for r in rec],
            forecast_total=fc.predicted_total,
            forecast_mape=fc.mape,
        )

    # ---- privacy-safe cloud summary --------------------------------------- #
    def cloud_summary(self) -> CloudSummary:
        hour = [0.0] * 24
        dow = [0.0] * 7
        cat_totals: dict[str, float] = {}
        total_spend = total_income = 0.0
        for t in self._txns:
            if t["is_credit"]:
                total_income += t["amount"]
                continue
            total_spend += t["amount"]
            hour[t["ts"].hour] += t["amount"]
            dow[t["ts"].weekday()] += t["amount"]
            cat_totals[t["category"]] = cat_totals.get(t["category"], 0.0) + t["amount"]

        flags = anomaly.detect(self._txns)
        rec = recurring.detect(self._txns)
        fc = forecast.forecast_spend(self._txns)
        splits = [
            {"peer": t["split_with"], "amount": t["amount"],
             "ts": t["ts"].isoformat()}
            for t in self._txns if t.get("is_split") and t.get("split_with")
        ]

        return CloudSummary(
            device_id=self.device_id,
            region=self.region,
            category_totals=cat_totals,
            hour_histogram=hour,
            dow_histogram=dow,
            n_transactions=len(self._txns),
            total_spend=total_spend,
            total_income=total_income,
            anomaly_count=len(flags),
            recurring_monthly=sum(r.monthly_estimate for r in rec
                                  if r.kind == "recurring"),
            forecast_next_30d=fc.predicted_total,
            split_events=splits,
        )

    def close(self) -> None:
        self._store.close()
