# CIBILSaaf Tracker 🇮🇳

**Same account, four bureaus — see what differs, which dispute deadlines are overdue,
and what the ₹100/day compensation clock says.**

Indians fighting a wrong or fake loan entry juggle four credit bureaus — **CIBIL,
Experian, Equifax and CRIF** — where the same account shows different balances, different
statuses, or is missing entirely, while a 30-day dispute-resolution deadline ticks by
untracked. CIBILSaaf Tracker diffs account data across all four bureaus and clocks every
dispute deadline with its compensation arithmetic.

> ⚠️ **Fictional / synthetic data only.** Never enter a real PAN, account number or credit
> report into this tool or its demo. Every lender, account and amount in `examples/` is
> invented. This is a calculator, not legal advice — verify the current RBI directions
> before claiming compensation.

- 🔒 **100% offline, stdlib-only Python** — nothing leaves your machine
- 🔀 **Cross-bureau matching** — lender-name aliases ("Alpha Bank" / "ALPHA BANK LTD" /
  "Alpha Bk") + masked account suffix group the same account together
- ⏰ **Deadline + compensation clock** — filed date + 30 days, then ₹100 per calendar day
  of delay, stopping on the resolution date
- 🌐 **Single-file web demo** — open `demo.html`, change the "as of" date, watch clocks move

## Demo

```console
$ python3 -m cibilsaaf examples/accounts.csv --as-of 2026-12-22
CIBILSaaf Tracker - 4-bureau diff (as of 2026-12-22)

Account                                        CIBIL      Experian       Equifax          CRIF
----------------------------------------------------------------------------------------------
Alpha Bank Credit Card XXXX4821                   ₹0       ₹12,500             —       ₹12,500
    ! Missing from Equifax
    ! Balance mismatch (spread ₹12,500): CIBIL ₹0, Experian ₹12,500, CRIF ₹12,500
    ! Status mismatch: CIBIL=Closed, Experian=Active, CRIF=Active
Gamma Cards Credit Card XXXX7710             ₹89,999       ₹89,999             —             —
    ! Missing from Equifax, CRIF
Beta Finance Personal Loan XXXX9034          ₹48,200       ₹47,950       ₹48,200       ₹48,200
    ! Balance mismatch (spread ₹250): CIBIL ₹48,200, Experian ₹47,950, Equifax ₹48,200, CRIF ₹48,200
Delta NBFC Consumer Loan XXXX2205            ₹15,000       ₹15,000       ₹15,000       ₹15,000
    ! Consistent across all bureaus reporting it

Dispute deadline + compensation clock (30 days, then ₹100/day):
    CIBIL     Gamma Cards Credit Card XXXX7710   filed 2026-11-01 deadline 2026-12-01  OVERDUE by 21 day(s)  compensation ₹2,100
    Experian  Gamma Cards Credit Card XXXX7710   filed 2026-11-01 deadline 2026-12-01  resolved 2026-11-25  compensation ₹0
    Experian  ALPHA BANK LTD Credit Card XXXX4821 filed 2026-11-10 deadline 2026-12-10  OVERDUE by 12 day(s)  compensation ₹1,200
    CRIF      Delta NBFC Consumer Loan XXXX2205  filed 2026-12-15 deadline 2027-01-14  23 day(s) left  compensation ₹0

Total compensation clock: ₹3,300
```

## Quick start

```bash
git clone <this-repo> && cd cibilsaaf-tracker
python3 -m cibilsaaf examples/accounts.csv --as-of 2026-12-22   # diff + clocks
python3 -m cibilsaaf examples/accounts.json --json              # JSON input/output
python3 -m unittest discover -s tests -v                        # 13 tests
# or just open demo.html in a browser
```

Requires Python 3.9+. No dependencies. `pip install .` also works (adds a `cibilsaaf` command).

## Input format

One row per bureau per account, CSV or JSON:

```csv
bureau,lender,account_ref,account_type,balance,status,opened_date,last_reported,dispute_filed_date,dispute_resolved_date
CIBIL,Alpha Bank,XXXX4821,Credit Card,0,Closed,2021-03-14,2026-11-30,,
Experian,ALPHA BANK LTD,XXXX4821,Credit Card,12500,Active,2021-03-14,2026-11-30,2026-11-10,
```

`account_ref` should be masked (e.g. `XXXX4821`) — matching uses only the last 4 digits.
`dispute_filed_date` / `dispute_resolved_date` are optional; each row with a filed date
gets its own clock.

## How it works

1. **Canonicalise** lender names (case/punctuation/suffix stripping + alias map) and group
   rows by `(canonical lender, account last-4)`.
2. **Diff** each group: bureaus missing the account, balance spread, status mismatch,
   opened-date mismatch.
3. **Clock** each dispute: `deadline = filed + 30 calendar days`;
   `compensation = max(0, end − deadline) × ₹100`, where `end` is the resolution date if
   resolved, otherwise the `--as-of` date. This mirrors RBI's framework of 30 days to
   resolve a credit-information dispute with ₹100/day compensation for delay.

## Honest limitations

- **No PDF/report parsing yet** — input is structured CSV/JSON you type or generate.
  Parsing real bureau PDFs is deliberately out of scope for the MVP because real reports
  contain sensitive personal data this project must never store.
- Matching is exact on `(lender, last-4)` after alias canonicalisation; bureaus that mask
  differently or report a renamed lender (mergers, ARC transfers) can split one account
  into two groups. Fuzzy matching is on the roadmap.
- The ₹100/day figure implements the headline RBI rule as a calculator. Real claims have
  conditions and exceptions (e.g. who caused the delay); this tool does not decide
  eligibility and is not legal/financial advice.
- Balance differences can be legitimate timing differences between bureau update cycles —
  the diff flags them for a human to judge, it does not declare them errors.

## Roadmap

- [ ] Fuzzy account matching (amount/date similarity) for renamed lenders
- [ ] Lender/bureau escalation letter generator (templates, no personal data stored)
- [ ] HTML report export from the CLI
- [ ] Score-change simulator on synthetic data

## Project structure

```
cibilsaaf/      core.py (matching, diff, clocks) · cli.py · __main__.py
examples/       fictional 4-bureau accounts.csv + accounts.json (planted mismatches)
tests/          13 unittest cases
demo.html       single-file offline demo with a movable "as of" date
```

## License

MIT — see [LICENSE](LICENSE). Built by **Tushar Parihar** ([Zanster01](https://github.com/Zanster01)) ·
part of an offline-first toolkit for Indian problems (SheetSaaf, SMSKhata, JobScamRadar).
