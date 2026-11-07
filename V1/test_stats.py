"""Unit tests for stats.py. Run from this folder: python -m unittest discover

The data is the example of the V1 plan: a month with a shared dinner (paid
by Erica) and a shared concert (paid by Tom).
"""

import unittest
from datetime import date

import stats
from models import Record

RATES = {"EUR": 1.0, "CNY": 0.13, "USD": 0.92, "GBP": 1.17}
CONFIG = {"user_name": "Erica", "rates_to_eur": RATES,
          "monthly_budget": {"food": 300.0, "transport": 40.0, "leisure": 80.0}}
ALL = ["Erica", "Tom", "Lina"]


def rec(rid, day, rtype, amount, cur, cat, payer="Erica", people=None, note=""):
    """Build a Record with short arguments."""
    return Record(id=rid, date=date.fromisoformat(day), type=rtype, amount=amount,
                  currency=cur, category=cat, payer=payer,
                  participants=people or [payer], note=note)


def october():
    """The example month of the plan (+ one record of September)."""
    return [
        rec(1, "2026-10-14", "expense", 13.80, "EUR", "food", note="lunch"),
        rec(2, "2026-10-15", "income", 500, "EUR", "salary", note="job"),
        rec(3, "2026-10-15", "expense", 60, "EUR", "food", people=ALL, note="dinner"),
        rec(4, "2026-10-15", "expense", 150, "CNY", "shopping", note="gift"),
        rec(5, "2026-10-16", "expense", 30, "EUR", "transport"),
        rec(6, "2026-10-20", "expense", 45, "EUR", "leisure", payer="Tom",
            people=ALL, note="concert"),
        rec(7, "2026-10-24", "expense", 240, "EUR", "food", note="groceries"),
        rec(8, "2026-09-30", "expense", 99, "EUR", "food", note="last month"),
    ]


class ToEurTest(unittest.TestCase):
    def test_conversion_and_rounding(self):
        self.assertEqual(stats.to_eur(150, "CNY", RATES), 19.5)
        self.assertEqual(stats.to_eur(0.5, "GBP", RATES), 0.59)
        with self.assertRaises(ValueError):
            stats.to_eur(1, "JPY", RATES)


class MonthlyReportTest(unittest.TestCase):
    def test_plan_example(self):
        report = stats.monthly_report(october(), "2026-10", CONFIG)
        self.assertEqual(report["income"], 500.0)
        self.assertEqual(report["expense"], 363.3)
        self.assertEqual(report["balance"], 136.7)
        self.assertEqual(report["by_category"],
                         {"food": 313.8, "shopping": 19.5, "transport": 30.0})

    def test_other_month_and_other_payer_are_ignored(self):
        report = stats.monthly_report(october(), "2026-09", CONFIG)
        self.assertEqual(report["expense"], 99.0)
        self.assertEqual(stats.monthly_report([], "2026-10", CONFIG)["balance"], 0.0)


class BudgetTest(unittest.TestCase):
    def setUp(self):
        self.report = stats.monthly_report(october(), "2026-10", CONFIG)

    def test_check_budget(self):
        over = stats.check_budget(self.report, CONFIG["monthly_budget"])
        self.assertEqual(over, [("food", 313.8, 300.0)])

    def test_equal_to_limit_is_not_over(self):
        report = {"by_category": {"food": 300.0}}
        self.assertEqual(stats.check_budget(report, {"food": 300.0}), [])

    def test_budget_rows(self):
        rows = stats.budget_rows(self.report, CONFIG["monthly_budget"])
        self.assertEqual(rows, [
            ("food", 313.8, 300.0, "OVER by 13.80"),
            ("transport", 30.0, 40.0, "OK"),
            ("shopping", 19.5, None, "-"),
            ("leisure", 0.0, 80.0, "OK"),
        ])


class AaSplitTest(unittest.TestCase):
    def test_plan_example(self):
        split = stats.aa_split(october(), RATES)
        self.assertEqual(list(split), ["Erica", "Tom", "Lina"])
        self.assertEqual(split["Erica"], (60.0, 35.0, 25.0))
        self.assertEqual(split["Tom"], (45.0, 35.0, 10.0))
        self.assertEqual(split["Lina"], (0.0, 35.0, -35.0))

    def test_shared_expenses(self):
        self.assertEqual([r.id for r in stats.shared_expenses(october())], [3, 6])

    def test_uneven_division_keeps_the_exact_total(self):
        records = [rec(i, "2026-10-01", "expense", 10, "EUR", "food", people=ALL)
                   for i in range(1, 8)]
        split = stats.aa_split(records, RATES)
        self.assertEqual(round(sum(b for _, _, b in split.values()), 2), 0.0)
        self.assertEqual(round(sum(s for _, s, _ in split.values()), 2), 70.0)
        shares = [s for _, s, _ in split.values()]
        self.assertLessEqual(max(shares) - min(shares), 0.02)  # extras are rotated

    def test_payer_outside_the_group_and_foreign_currency(self):
        records = [rec(1, "2026-10-01", "expense", 100, "CNY", "food",
                       payer="Tom", people=["Erica", "Lina"])]
        split = stats.aa_split(records, RATES)
        self.assertEqual(split["Tom"], (13.0, 0.0, 13.0))
        self.assertEqual(split["Erica"][1], 6.5)

    def test_single_person_and_income_records_are_ignored(self):
        records = [rec(1, "2026-10-01", "expense", 10, "EUR", "food"),
                   rec(2, "2026-10-01", "income", 10, "EUR", "gift", people=ALL)]
        self.assertEqual(stats.aa_split(records, RATES), {})


if __name__ == "__main__":
    unittest.main()
