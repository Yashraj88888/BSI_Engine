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
    """Aggregated, privacy-safe payload sent to the cloud (never raw rows).
    Every field below is itself an on-device AGGREGATE (a total, a histogram,
    a distribution statistic, a single scalar score) — the fine-grained
    per-transaction rows behind them never leave this device."""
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
    # --- behavioural-statistics aggregates (cloud/statistics.py) ---
    vendor_totals: dict[str, float] = field(default_factory=dict)     # top-N by spend
    vendor_counts: dict[str, int] = field(default_factory=dict)       # top-N by frequency
    channel_totals: dict[str, float] = field(default_factory=dict)    # spend by UPI/CARD/...
    amount_stats: dict[str, float] = field(default_factory=dict)      # mean/median/std/percentiles
    dom_histogram: list[float] = field(default_factory=list)          # 31-bin day-of-month spend
    weekend_ratio: float = 0.0                 # weekend spend / total spend
    inter_txn_gap_days: dict[str, float] = field(default_factory=dict)  # mean/median gap
    savings_rate: float | None = None          # (income - spend) / income
    forecast_mape: float = 0.0
    anomaly_auc: float | None = None           # device-local AUC vs injected ground truth
    n_unique_vendors: int = 0
    n_unique_categories: int = 0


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
                "is_injected_anomaly": getattr(tx, "is_injected_anomaly", False),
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
        dom = [0.0] * 31
        cat_totals: dict[str, float] = {}
        vendor_totals: dict[str, float] = {}
        vendor_counts: dict[str, int] = {}
        channel_totals: dict[str, float] = {}
        total_spend = total_income = 0.0
        weekend_spend = 0.0
        debit_amounts: list[float] = []
        debit_times: list[datetime] = []

        for t in self._txns:
            if t["is_credit"]:
                total_income += t["amount"]
                continue
            total_spend += t["amount"]
            hour[t["ts"].hour] += t["amount"]
            dow[t["ts"].weekday()] += t["amount"]
            dom[t["ts"].day - 1] += t["amount"]
            cat_totals[t["category"]] = cat_totals.get(t["category"], 0.0) + t["amount"]
            vendor_totals[t["vendor"]] = vendor_totals.get(t["vendor"], 0.0) + t["amount"]
            vendor_counts[t["vendor"]] = vendor_counts.get(t["vendor"], 0) + 1
            channel_totals[t["channel"]] = channel_totals.get(t["channel"], 0.0) + t["amount"]
            if t["ts"].weekday() >= 5:
                weekend_spend += t["amount"]
            debit_amounts.append(t["amount"])
            debit_times.append(t["ts"])

        flags = anomaly.detect(self._txns)
        rec = recurring.detect(self._txns)
        fc = forecast.forecast_spend(self._txns)
        splits = [
            {"peer": t["split_with"], "amount": t["amount"],
             "ts": t["ts"].isoformat()}
            for t in self._txns if t.get("is_split") and t.get("split_with")
        ]

        # Top-N vendors only (bounds payload size and avoids exposing the
        # long tail of one-off, potentially identifying merchant visits).
        top_vendor_totals = dict(
            sorted(vendor_totals.items(), key=lambda kv: -kv[1])[:config.VENDOR_TOP_N])
        top_vendor_counts = dict(
            sorted(vendor_counts.items(), key=lambda kv: -kv[1])[:config.VENDOR_TOP_N])

        amounts = np.array(debit_amounts) if debit_amounts else np.zeros(1)
        amount_stats = {
            "mean": round(float(amounts.mean()), 2),
            "median": round(float(np.median(amounts)), 2),
            "std": round(float(amounts.std()), 2),
            "min": round(float(amounts.min()), 2),
            "max": round(float(amounts.max()), 2),
            "p25": round(float(np.percentile(amounts, 25)), 2),
            "p75": round(float(np.percentile(amounts, 75)), 2),
            "p90": round(float(np.percentile(amounts, 90)), 2),
            "p95": round(float(np.percentile(amounts, 95)), 2),
        }

        ordered_times = sorted(debit_times)
        if len(ordered_times) >= 2:
            gaps = np.array([
                (ordered_times[i + 1] - ordered_times[i]).total_seconds() / 86400.0
                for i in range(len(ordered_times) - 1)
            ])
            gaps = gaps[gaps >= 0]
            gap_stats = {
                "mean_days": round(float(gaps.mean()), 2) if len(gaps) else 0.0,
                "median_days": round(float(np.median(gaps)), 2) if len(gaps) else 0.0,
            }
        else:
            gap_stats = {"mean_days": 0.0, "median_days": 0.0}

        weekend_ratio = weekend_spend / total_spend if total_spend > 0 else 0.0
        savings_rate = ((total_income - total_spend) / total_income
                       if total_income > 0 else None)

        labels = np.array([1 if t.get("is_injected_anomaly") else 0
                           for t in self._txns])
        scores = anomaly.anomaly_scores(self._txns)
        auc = anomaly.local_auc(scores, labels)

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
            vendor_totals=top_vendor_totals,
            vendor_counts=top_vendor_counts,
            channel_totals=channel_totals,
            amount_stats=amount_stats,
            dom_histogram=dom,
            weekend_ratio=round(weekend_ratio, 4),
            inter_txn_gap_days=gap_stats,
            savings_rate=round(savings_rate, 4) if savings_rate is not None else None,
            forecast_mape=fc.mape,
            anomaly_auc=auc,
            n_unique_vendors=len(vendor_totals),
            n_unique_categories=len(cat_totals),
        )

    def close(self) -> None:
        self._store.close()
