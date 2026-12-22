"""CLI: python -m cibilsaaf INPUT.csv|INPUT.json [--as-of YYYY-MM-DD] [--json]"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date

from .core import BUREAUS, diff_accounts, dispute_clocks, load_accounts

DISCLAIMER = ("Fictional/synthetic data only - never enter a real PAN or credit report. "
              "Calculator, not legal advice; verify current RBI directions before claiming.")


def format_report(entries, clocks, as_of) -> str:
    lines = [f"CIBILSaaf Tracker - 4-bureau diff (as of {as_of.isoformat()})", ""]
    header = f"{'Account':<38}" + "".join(f"{b:>14}" for b in BUREAUS)
    lines += [header, "-" * len(header)]
    for e in entries:
        cells = "".join(
            (f"₹{e.balances[b]:,.0f}" if b in e.balances else "—").rjust(14)
            for b in BUREAUS)
        lines.append(f"{e.label[:37]:<38}{cells}")
        for issue in e.issues:
            lines.append(f"    ! {issue}")
    lines += ["", "Dispute deadline + compensation clock (30 days, then ₹100/day):"]
    if not clocks:
        lines.append("    (no disputes in input)")
    for c in clocks:
        state = (f"resolved {c.resolved.isoformat()}" if c.resolved
                 else f"{c.days_remaining} day(s) left" if c.days_remaining >= 0
                 else f"OVERDUE by {c.overdue_days} day(s)")
        lines.append(f"    {c.bureau:<9} {c.account[:40]:<41} filed {c.filed.isoformat()} "
                     f"deadline {c.deadline.isoformat()}  {state}  "
                     f"compensation ₹{c.compensation_due:,}")
    total = sum(c.compensation_due for c in clocks)
    lines += ["", f"Total compensation clock: ₹{total:,}", "", DISCLAIMER]
    return "\n".join(lines)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="cibilsaaf",
        description="Diff synthetic 4-bureau account data and clock dispute deadlines (offline).")
    p.add_argument("input", help="CSV or JSON file of account rows (fictional data only)")
    p.add_argument("--as-of", help="check date YYYY-MM-DD (default: today)")
    p.add_argument("--json", action="store_true", help="output JSON instead of text")
    args = p.parse_args(argv)
    as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
    try:
        with open(args.input, encoding="utf-8") as fh:
            accounts = load_accounts(fh.read())
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    entries, clocks = diff_accounts(accounts), dispute_clocks(accounts, as_of)
    if args.json:
        print(json.dumps({"as_of": as_of.isoformat(),
                          "diff": [e.to_dict() for e in entries],
                          "disputes": [c.to_dict() for c in clocks],
                          "total_compensation_due_inr": sum(c.compensation_due for c in clocks),
                          "disclaimer": DISCLAIMER}, indent=2, ensure_ascii=False))
    else:
        print(format_report(entries, clocks, as_of))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
