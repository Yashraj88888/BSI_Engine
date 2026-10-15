"""On-device SMS / transaction-text parser.

Turns a raw bank/UPI SMS into a structured record: amount, vendor, channel,
credit-vs-debit and timestamp. Pure regex + heuristics so it is cheap enough to
run the moment a message arrives, with nothing leaving the device.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

import config

_AMOUNT_RE = re.compile(
    r"(?:rs\.?|inr)\s*([0-9][0-9,]*\.?[0-9]{0,2})", re.IGNORECASE
)
_CREDIT_RE = re.compile(r"credit|received|credited", re.IGNORECASE)
_CHANNEL_RE = re.compile(r"\b(UPI|CARD|NETBANKING|WALLET|CASH|IMPS)\b", re.IGNORECASE)
# vendor after "to <Vendor>" / "from <Vendor>" / "for <Vendor>"
_VENDOR_RE = re.compile(
    r"(?:to|from|for)\s+([A-Za-z0-9][A-Za-z0-9 &'.\-]{1,30}?)"
    r"(?:\s+(?:on|via|\(|txn|[0-9]{2}[-/]))",
    re.IGNORECASE,
)
_DATE_RES = [
    re.compile(r"(\d{2}-[A-Za-z]{3}-\d{2} \d{2}:\d{2})"),
    re.compile(r"(\d{2}/\d{2}/\d{4} \d{2}:\d{2})"),
    re.compile(r"(\d{2}-\d{2}-\d{2})"),
]
_DATE_FMTS = ["%d-%b-%y %H:%M", "%d/%m/%Y %H:%M", "%d-%m-%y"]


@dataclass
class ParsedTxn:
    amount: float | None
    vendor: str
    channel: str
    is_credit: bool
    ts: datetime | None
    raw: str

    @property
    def ok(self) -> bool:
        return self.amount is not None and self.amount > 0


def _parse_date(text: str) -> datetime | None:
    for rgx, fmt in zip(_DATE_RES, _DATE_FMTS):
        m = rgx.search(text)
        if m:
            try:
                return datetime.strptime(m.group(1), fmt)
            except ValueError:
                continue
    return None


def parse_sms(text: str) -> ParsedTxn:
    """Parse a single SMS string into a :class:`ParsedTxn`."""
    amount = None
    m = _AMOUNT_RE.search(text)
    if m:
        try:
            amount = float(m.group(1).replace(",", ""))
        except ValueError:
            amount = None

    channel_m = _CHANNEL_RE.search(text)
    channel = channel_m.group(1).upper() if channel_m else "UPI"
    if channel == "IMPS":
        channel = "NETBANKING"

    vendor_m = _VENDOR_RE.search(text)
    vendor = vendor_m.group(1).strip() if vendor_m else "Unknown"
    # Trim trailing noise tokens the regex may have grabbed.
    vendor = re.sub(r"\s+(A/c|Ref).*$", "", vendor, flags=re.IGNORECASE).strip()

    return ParsedTxn(
        amount=amount,
        vendor=vendor or "Unknown",
        channel=channel if channel in config.CHANNELS else "UPI",
        is_credit=bool(_CREDIT_RE.search(text)),
        ts=_parse_date(text),
        raw=text,
    )
