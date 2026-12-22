"""Core engine: match the same account across 4 bureaus, diff it, clock disputes.

Pure standard library, fully offline. Input is a CSV or JSON list of account
rows (one row per bureau per account) using FICTIONAL data:

    bureau,lender,account_ref,account_type,balance,status,opened_date,
    last_reported,dispute_filed_date,dispute_resolved_date

Matching: accounts are grouped by (canonical lender, last 4 of account_ref),
so "Alpha Bank" / "ALPHA BANK LTD" rows for card XXXX4821 land together even
when bureaus spell the lender differently.

Compensation clock: RBI's framework gives credit information companies /
lenders 30 calendar days to resolve a dispute, with Rs 100 per calendar day
of delay payable to the complainant. This module implements exactly that
arithmetic as a *calculator* - it is not legal advice, and eligibility,
exceptions and the current RBI directions must be verified before claiming.
"""
from __future__ import annotations

import csv
import io
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

BUREAUS = ("CIBIL", "Experian", "Equifax", "CRIF")
RESOLUTION_DAYS = 30
COMPENSATION_PER_DAY = 100  # rupees, per calendar day of delay

_ALIASES = {
    "alpha bk": "alpha bank", "alpha bank ltd": "alpha bank",
    "beta fin": "beta finance", "beta finance ltd": "beta finance",
    "gamma card": "gamma cards", "gamma cards ltd": "gamma cards",
    "delta nbfc ltd": "delta nbfc",
}


def canonical_lender(name: str) -> str:
    s = re.sub(r"[^a-z0-9 ]", " ", (name or "").lower())
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\b(pvt|private|limited|ltd|india)\b", "", s).strip()
    s = re.sub(r"\s+", " ", s)
    return _ALIASES.get(s, s)


def last4(ref: str) -> str:
    digits = re.sub(r"\D", "", ref or "")
    return digits[-4:] if digits else (ref or "").strip().lower()


def _parse_date(value):
    if not value:
        return None
    return date.fromisoformat(str(value).strip())


@dataclass
class Account:
    bureau: str
    lender: str
    account_ref: str
    account_type: str = ""
    balance: float = 0.0
    status: str = ""
    opened_date: date = None
    last_reported: date = None
    dispute_filed_date: date = None
    dispute_resolved_date: date = None

    @property
    def key(self):
        return (canonical_lender(self.lender), last4(self.account_ref))

    @property
    def label(self):
        return f"{self.lender} {self.account_type} {self.account_ref}".strip()


def _row_to_account(row: dict) -> Account:
    bureau = str(row.get("bureau", "")).strip()
    match = [b for b in BUREAUS if b.lower() == bureau.lower()]
    if not match:
        raise ValueError(f"unknown bureau {bureau!r}; expected one of {BUREAUS}")
    balance = str(row.get("balance", "0")).replace(",", "").replace("₹", "").strip() or "0"
    return Account(
        bureau=match[0],
        lender=str(row.get("lender", "")).strip(),
        account_ref=str(row.get("account_ref", "")).strip(),
        account_type=str(row.get("account_type", "")).strip(),
        balance=float(balance),
        status=str(row.get("status", "")).strip(),
        opened_date=_parse_date(row.get("opened_date")),
        last_reported=_parse_date(row.get("last_reported")),
        dispute_filed_date=_parse_date(row.get("dispute_filed_date")),
        dispute_resolved_date=_parse_date(row.get("dispute_resolved_date")),
    )


def load_accounts(text: str) -> list:
    """Parse CSV or JSON account rows (auto-detected) into Account objects."""
    text = text.strip()
    if not text:
        raise ValueError("empty input")
    if text.startswith("[") or text.startswith("{"):
        data = json.loads(text)
        rows = data["accounts"] if isinstance(data, dict) else data
    else:
        rows = list(csv.DictReader(io.StringIO(text)))
    accounts = [_row_to_account(r) for r in rows if any(str(v).strip() for v in r.values() if v)]
    if not accounts:
        raise ValueError("no account rows found")
    return accounts


@dataclass
class DiffEntry:
    label: str
    present_in: list
    missing_from: list
    balances: dict          # bureau -> balance
    statuses: dict          # bureau -> status
    issues: list = field(default_factory=list)

    @property
    def balance_spread(self) -> float:
        vals = list(self.balances.values())
        return (max(vals) - min(vals)) if len(vals) > 1 else 0.0

    def to_dict(self):
        return {"account": self.label, "present_in": self.present_in,
                "missing_from": self.missing_from, "balances": self.balances,
                "balance_spread": self.balance_spread, "statuses": self.statuses,
                "issues": self.issues}


def diff_accounts(accounts: list) -> list:
    """Group rows by account and report every cross-bureau mismatch."""
    groups = defaultdict(list)
    for acc in accounts:
        groups[acc.key].append(acc)
    entries = []
    for rows in groups.values():
        by_bureau = {r.bureau: r for r in rows}
        present = [b for b in BUREAUS if b in by_bureau]
        missing = [b for b in BUREAUS if b not in by_bureau]
        balances = {b: by_bureau[b].balance for b in present}
        statuses = {b: by_bureau[b].status for b in present if by_bureau[b].status}
        entry = DiffEntry(label=rows[0].label, present_in=present,
                          missing_from=missing, balances=balances, statuses=statuses)
        if missing:
            entry.issues.append(f"Missing from {', '.join(missing)}")
        if entry.balance_spread > 0:
            detail = ", ".join(f"{b} ₹{v:,.0f}" for b, v in balances.items())
            entry.issues.append(
                f"Balance mismatch (spread ₹{entry.balance_spread:,.0f}): {detail}")
        if len({s.lower() for s in statuses.values()}) > 1:
            detail = ", ".join(f"{b}={s}" for b, s in statuses.items())
            entry.issues.append(f"Status mismatch: {detail}")
        opened = {r.opened_date for r in rows if r.opened_date}
        if len(opened) > 1:
            entry.issues.append("Opened-date mismatch: " +
                                ", ".join(sorted(d.isoformat() for d in opened)))
        if not entry.issues:
            entry.issues.append("Consistent across all bureaus reporting it")
        entries.append(entry)
    entries.sort(key=lambda e: (e.missing_from == [], e.label))
    return entries


@dataclass
class DisputeClock:
    account: str
    bureau: str
    filed: date
    deadline: date
    resolved: date = None
    days_remaining: int = 0     # negative once overdue (as of the check date)
    overdue_days: int = 0
    compensation_due: int = 0   # rupees, Rs 100 x overdue calendar days

    def to_dict(self):
        return {"account": self.account, "bureau": self.bureau,
                "filed": self.filed.isoformat(), "deadline": self.deadline.isoformat(),
                "resolved": self.resolved.isoformat() if self.resolved else None,
                "days_remaining": self.days_remaining,
                "overdue_days": self.overdue_days,
                "compensation_due_inr": self.compensation_due}


def compensation(filed: date, end: date) -> tuple:
    """(deadline, overdue_days, rupees) for a dispute filed -> end date.

    The clock stops on the resolution date if resolved, else runs to the
    check date. Delay counts calendar days beyond filed + 30 days.
    """
    deadline = filed + timedelta(days=RESOLUTION_DAYS)
    overdue = max(0, (end - deadline).days)
    return deadline, overdue, overdue * COMPENSATION_PER_DAY


def dispute_clocks(accounts: list, as_of: date) -> list:
    clocks = []
    for acc in accounts:
        if not acc.dispute_filed_date:
            continue
        end = acc.dispute_resolved_date or as_of
        deadline, overdue, rupees = compensation(acc.dispute_filed_date, end)
        clocks.append(DisputeClock(
            account=acc.label, bureau=acc.bureau, filed=acc.dispute_filed_date,
            deadline=deadline, resolved=acc.dispute_resolved_date,
            days_remaining=(deadline - end).days, overdue_days=overdue,
            compensation_due=rupees))
    clocks.sort(key=lambda c: c.deadline)
    return clocks
