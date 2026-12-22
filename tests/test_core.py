import unittest
from datetime import date

from cibilsaaf import (canonical_lender, compensation, diff_accounts,
                       dispute_clocks, load_accounts)

CSV = open("examples/accounts.csv", encoding="utf-8").read()


class TestMatchingAndDiff(unittest.TestCase):
    def setUp(self):
        self.accounts = load_accounts(CSV)
        self.entries = {e.label.split()[0]: e for e in diff_accounts(self.accounts)}

    def test_lender_aliases_canonicalise(self):
        self.assertEqual(canonical_lender("ALPHA BANK LTD"), canonical_lender("Alpha Bk"))
        self.assertEqual(canonical_lender("Beta Fin"), canonical_lender("Beta Finance Ltd"))

    def test_four_accounts_grouped_across_bureaus(self):
        self.assertEqual(len(self.entries), 4)

    def test_missing_bureau_detected(self):
        alpha = self.entries["Alpha"]
        self.assertEqual(alpha.missing_from, ["Equifax"])
        self.assertTrue(any("Missing from Equifax" in i for i in alpha.issues))

    def test_balance_and_status_mismatch_detected(self):
        alpha = self.entries["Alpha"]
        self.assertEqual(alpha.balance_spread, 12500)
        self.assertTrue(any("Balance mismatch" in i for i in alpha.issues))
        self.assertTrue(any("Status mismatch" in i for i in alpha.issues))

    def test_small_balance_mismatch_detected(self):
        self.assertEqual(self.entries["Beta"].balance_spread, 250)

    def test_consistent_account_has_no_mismatch(self):
        delta = self.entries["Delta"]
        self.assertEqual(delta.missing_from, [])
        self.assertTrue(any("Consistent" in i for i in delta.issues))

    def test_unknown_bureau_rejected(self):
        with self.assertRaises(ValueError):
            load_accounts("bureau,lender,account_ref,balance\nFooBank,Alpha,XXXX1,10\n")

    def test_json_input(self):
        accounts = load_accounts(open("examples/accounts.json", encoding="utf-8").read())
        self.assertEqual(len(accounts), 2)
        self.assertEqual(diff_accounts(accounts)[0].balance_spread, 12500)

    def test_empty_input_rejected(self):
        with self.assertRaises(ValueError):
            load_accounts("  ")


class TestCompensationClock(unittest.TestCase):
    def test_deadline_is_filed_plus_30_days(self):
        deadline, overdue, rupees = compensation(date(2026, 11, 1), date(2026, 11, 20))
        self.assertEqual(deadline, date(2026, 12, 1))
        self.assertEqual((overdue, rupees), (0, 0))

    def test_overdue_days_pay_100_each(self):
        deadline, overdue, rupees = compensation(date(2026, 11, 1), date(2026, 12, 22))
        self.assertEqual((overdue, rupees), (21, 2100))

    def test_resolved_on_deadline_pays_nothing(self):
        _, overdue, rupees = compensation(date(2026, 11, 1), date(2026, 12, 1))
        self.assertEqual((overdue, rupees), (0, 0))

    def test_clocks_from_example_as_of_2026_12_22(self):
        clocks = dispute_clocks(load_accounts(CSV), date(2026, 12, 22))
        by_bureau = {(c.bureau, c.account.split()[0].title()): c for c in clocks}
        # Gamma/CIBIL filed 1 Nov, unresolved -> 21 days overdue -> Rs 2,100
        self.assertEqual(by_bureau[("CIBIL", "Gamma")].compensation_due, 2100)
        # Gamma/Experian resolved 25 Nov, inside deadline -> Rs 0
        self.assertEqual(by_bureau[("Experian", "Gamma")].compensation_due, 0)
        # Alpha/Experian filed 10 Nov -> deadline 10 Dec -> 12 days -> Rs 1,200
        self.assertEqual(by_bureau[("Experian", "Alpha")].compensation_due, 1200)
        # Delta/CRIF filed 15 Dec -> still inside deadline
        delta = by_bureau[("CRIF", "Delta")]
        self.assertEqual(delta.compensation_due, 0)
        self.assertEqual(delta.days_remaining, 23)


if __name__ == "__main__":
    unittest.main()
