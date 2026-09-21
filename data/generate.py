"""Synthetic transaction data generator.

Produces realistic bank/UPI *SMS-style* strings for a fleet of simulated
Android phones across several regions. Each device gets its own spending
personality (recurring bills, favourite merchants, income cadence, group
splits) so the federated fleet is non-IID — exactly the "limited/heterogeneous
local data" condition called out in the literature-survey gap.

Nothing here leaves a device in the real system; this module only exists to
seed the simulation.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import config


# Merchant catalogue: merchant name -> canonical category.
MERCHANTS = {
    "Food": ["Swiggy", "Zomato", "Dominos", "KFC", "Chaayos", "Third Wave Coffee"],
    "Groceries": ["BigBasket", "Blinkit", "Zepto", "DMart", "Reliance Fresh"],
    "Transport": ["Uber", "Ola", "RapidoBike", "IRCTC", "IndianOil", "HPCL"],
    "Shopping": ["Amazon", "Flipkart", "Myntra", "Ajio", "Croma"],
    "Utilities": ["Airtel", "Jio", "BESCOM", "ACT Fibernet", "Tata Power"],
    "Entertainment": ["Netflix", "Spotify", "BookMyShow", "PVR", "Hotstar"],
    "Health": ["Apollo Pharmacy", "PharmEasy", "1mg", "Cult Fit", "Practo"],
    "Rent": ["NoBroker Rent", "Landlord UPI", "NestAway"],
    "Transfer": ["UPI Transfer", "IMPS Transfer", "Split Settle"],
    "Income": ["Salary Credit", "Freelance Payout", "Interest Credit"],
    "Misc": ["ATM Withdrawal", "Misc Merchant", "Donation"],
}

# Typical amount ranges (INR) per category: (mean, spread).
AMOUNT_PROFILE = {
    "Food": (320, 180),
    "Groceries": (850, 500),
    "Transport": (210, 160),
    "Shopping": (1900, 1600),
    "Utilities": (700, 420),
    "Entertainment": (350, 250),
    "Health": (640, 520),
    "Rent": (18000, 4000),
    "Transfer": (1500, 1400),
    "Income": (52000, 12000),
    "Misc": (500, 400),
}

# Recurring bills that repeat on a monthly-ish cadence.
RECURRING_CATEGORIES = ["Rent", "Utilities", "Entertainment"]


@dataclass
class Transaction:
    """One structured transaction (post-parsing ground truth)."""

    device_id: str
    ts: datetime
    vendor: str
    amount: float
    channel: str
    category: str            # ground-truth label (merchant code / user correction)
    region: str
    is_split: bool = False
    split_with: str | None = None
    raw_sms: str = ""
    is_injected_anomaly: bool = False   # ground truth for anomaly-detector AUC

    def as_dict(self) -> dict:
        d = self.__dict__.copy()
        d["ts"] = self.ts.isoformat()
        return d


def _sms(vendor: str, amount: float, channel: str, ts: datetime, credit: bool) -> str:
    """Render a plausible bank SMS for the parser to consume."""
    acct = f"XX{random.randint(1000, 9999)}"
    verb = "credited to" if credit else "debited from"
    ref = random.randint(100000000, 999999999)
    templates = [
        f"Rs.{amount:.2f} {verb} A/c {acct} via {channel} to {vendor} on "
        f"{ts.strftime('%d-%b-%y %H:%M')}. Ref {ref}. -Bank",
        f"INR {amount:.2f} {'received from' if credit else 'paid to'} {vendor} "
        f"({channel}) {ts.strftime('%d/%m/%Y %H:%M')}. Avl Bal updated. Ref:{ref}",
        f"Your A/c {acct} {'is credited' if credit else 'is debited'} by Rs "
        f"{amount:.0f} for {vendor} {channel} txn. {ts.strftime('%d-%m-%y')}",
    ]
    return random.choice(templates)


def _amount(category: str, rng: random.Random) -> float:
    mean, spread = AMOUNT_PROFILE[category]
    val = rng.gauss(mean, spread * 0.4)
    return round(max(15.0, val), 2)


# Discretionary (non-recurring) spend categories and their population-average
# weights. Real weights are perturbed per device (see DeviceProfile.affinity)
# so devices have genuinely different spending *personalities*, not just
# different recurring-bill timing — this is what makes cohort/persona
# clustering downstream (cloud/statistics.py) find real behavioural structure
# instead of collapsing every device into the same population average.
DISCRETIONARY_CATEGORIES = ["Food", "Groceries", "Transport", "Shopping",
                           "Entertainment", "Health", "Misc"]
_DISCRETIONARY_BASE_WEIGHTS = [0.26, 0.18, 0.2, 0.12, 0.1, 0.08, 0.06]


@dataclass
class DeviceProfile:
    device_id: str
    region: str
    salary_day: int
    recurring_day: dict = field(default_factory=dict)
    favourite: dict = field(default_factory=dict)
    affinity: dict = field(default_factory=dict)   # per-category spending-personality multiplier


def _make_profile(idx: int, rng: random.Random) -> DeviceProfile:
    region = rng.choice(config.REGIONS)
    prof = DeviceProfile(
        device_id=f"dev-{idx:03d}",
        region=region,
        salary_day=rng.randint(1, 5),
    )
    for cat in RECURRING_CATEGORIES:
        prof.recurring_day[cat] = rng.randint(1, 28)
        prof.favourite[cat] = rng.choice(MERCHANTS[cat])
    prof.affinity = {c: rng.uniform(0.5, 2.2) for c in DISCRETIONARY_CATEGORIES}
    return prof


def generate_device_transactions(
    idx: int, rng: random.Random, days: int = 120
) -> list[Transaction]:
    """Generate one device's transaction history over `days` days."""
    prof = _make_profile(idx, rng)
    start = datetime.now() - timedelta(days=days)
    txns: list[Transaction] = []

    n_target = rng.randint(*config.TXNS_PER_DEVICE)
    end_time = start + timedelta(days=days)
    # 1) Recurring bills + salary — deterministic cadence within observation window.
    for month in range(days // 30 + 2):
        base = start + timedelta(days=30 * month)
        # Salary
        sal_ts = base.replace(hour=10, minute=rng.randint(0, 59)) + timedelta(
            days=prof.salary_day
        )
        if sal_ts <= end_time:
            vendor = rng.choice(MERCHANTS["Income"])
            amt = _amount("Income", rng)
            txns.append(
                Transaction(prof.device_id, sal_ts, vendor, amt, "NETBANKING",
                            "Income", prof.region,
                            raw_sms=_sms(vendor, amt, "NETBANKING", sal_ts, True))
            )
        # Recurring bills
        for cat, day in prof.recurring_day.items():
            ts = base.replace(hour=rng.randint(8, 21), minute=rng.randint(0, 59)) + \
                timedelta(days=day)
            if ts <= end_time:
                vendor = prof.favourite[cat]
                amt = _amount(cat, rng)
                ch = rng.choice(["UPI", "CARD", "NETBANKING"])
                txns.append(
                    Transaction(prof.device_id, ts, vendor, amt, ch, cat, prof.region,
                                raw_sms=_sms(vendor, amt, ch, ts, False))
                )

    # 2) Everyday discretionary spending — each device's own affinity-weighted
    # mix, not the population-average mix, so different devices genuinely
    # favour different categories (a real, discoverable spending persona).
    discretionary = DISCRETIONARY_CATEGORIES
    raw_weights = [w * prof.affinity[c] for c, w in zip(discretionary, _DISCRETIONARY_BASE_WEIGHTS)]
    wsum = sum(raw_weights)
    weights = [w / wsum for w in raw_weights]
    while len(txns) < n_target:
        cat = rng.choices(discretionary, weights=weights)[0]
        offset = rng.uniform(0, days)
        ts = start + timedelta(days=offset)
        ts = ts.replace(hour=_realistic_hour(cat, rng), minute=rng.randint(0, 59))
        vendor = rng.choice(MERCHANTS[cat])
        amt = _amount(cat, rng)
        ch = rng.choice(config.CHANNELS[:4])
        txns.append(
            Transaction(prof.device_id, ts, vendor, amt, ch, cat, prof.region,
                        raw_sms=_sms(vendor, amt, ch, ts, False))
        )

    # 3) Group-split events (feed the cloud relational graph).
    n_splits = rng.randint(2, 6)
    for _ in range(n_splits):
        offset = rng.uniform(0, days)
        ts = (start + timedelta(days=offset)).replace(hour=rng.randint(12, 23))
        amt = _amount("Transfer", rng)
        peer = f"dev-{rng.randint(0, config.N_DEVICES - 1):03d}"
        if peer == prof.device_id:
            continue
        txns.append(
            Transaction(prof.device_id, ts, "Split Settle", amt, "UPI",
                        "Transfer", prof.region, is_split=True, split_with=peer,
                        raw_sms=_sms("Split Settle", amt, "UPI", ts, False))
        )

    # 4) A few genuine anomalies (large one-off spends) for anomaly detection.
    lo, hi = config.INJECTED_ANOMALY_TAIL
    for _ in range(rng.randint(1, 3)):
        cat = rng.choice(["Shopping", "Health", "Misc"])
        offset = rng.uniform(0, days)
        ts = (start + timedelta(days=offset)).replace(hour=rng.randint(9, 22))
        mean, spread = AMOUNT_PROFILE[cat]
        amt = round(mean + spread * rng.uniform(lo, hi), 2)  # far tail
        vendor = rng.choice(MERCHANTS[cat])
        txns.append(
            Transaction(prof.device_id, ts, vendor, amt, "CARD", cat, prof.region,
                        raw_sms=_sms(vendor, amt, "CARD", ts, False),
                        is_injected_anomaly=True)
        )

    txns.sort(key=lambda t: t.ts)
    return txns


def _realistic_hour(cat: str, rng: random.Random) -> int:
    if cat == "Food":
        return rng.choice([8, 9, 13, 13, 20, 21, 21])
    if cat == "Transport":
        return rng.choice([8, 9, 10, 18, 19, 20])
    if cat == "Entertainment":
        return rng.choice([19, 20, 21, 22])
    return rng.randint(8, 22)


def generate_fleet(n_devices: int | None = None,
                   seed: int = config.RANDOM_SEED) -> dict[str, list[Transaction]]:
    """Generate transactions for the whole simulated fleet."""
    n_devices = n_devices or config.N_DEVICES
    rng = random.Random(seed)
    fleet: dict[str, list[Transaction]] = {}
    for idx in range(n_devices):
        dev_rng = random.Random(seed + idx * 7919)
        txns = generate_device_transactions(idx, dev_rng)
        fleet[f"dev-{idx:03d}"] = txns
    return fleet


if __name__ == "__main__":
    fleet = generate_fleet(3)
    for dev, txns in fleet.items():
        print(f"\n=== {dev} ({len(txns)} txns) ===")
        for t in txns[:4]:
            print(" ", t.raw_sms)
