"""Tests of the pie chart, the yearly report and the line chart (analysis.py).

Run all the tests from the v2 folder:  python -m unittest discover tests
The charts are written into a temporary folder.
"""

import os
import sys
import tempfile
import unittest
from datetime import date
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import analysis  # noqa: E402
import stats  # noqa: E402
from models import Record  # noqa: E402
from storage import StorageError  # noqa: E402

try:
    import matplotlib  # noqa: F401
    import pandas  # noqa: F401
    HAVE_LIBS = True
except ImportError:
    HAVE_LIBS = False

RATES = {"EUR": 1.0, "CNY": 0.13, "USD": 0.92, "GBP": 1.17}
CONFIG = {"user_name": "Erica", "rates_to_eur": RATES,
          "monthly_budget": {"food": 300.0, "transport": 40.0, "leisure": 80.0}}
PNG = b"\x89PNG\r\n\x1a\n"


def rec(rid, day, rtype, amount, cur, cat, payer="Erica", people=None):
    """Build a Record with short arguments."""
    return Record(id=rid, date=date.fromisoformat(day), type=rtype, amount=amount,
                  currency=cur, category=cat, payer=payer,
                  participants=people or [payer])


def plan_year():
    """September and October 2026 of the plan, plus records that must be ignored."""
    return [
        rec(1, "2026-09-03", "income", 500, "EUR", "salary"),
        rec(2, "2026-09-10", "expense", 200.2, "EUR", "food"),
        rec(3, "2026-09-12", "expense", 210, "EUR", "rent"),
        rec(4, "2026-10-14", "expense", 13.8, "EUR", "food"),
        rec(5, "2026-10-15", "income", 500, "EUR", "salary"),
        rec(6, "2026-10-15", "expense", 60, "EUR", "food"),
        rec(7, "2026-10-15", "expense", 150, "CNY", "shopping"),
        rec(8, "2026-10-16", "expense", 30, "EUR", "transport"),
        rec(9, "2026-10-24", "expense", 240, "EUR", "food"),
        rec(10, "2026-10-20", "expense", 45, "EUR", "leisure", payer="Tom",
            people=["Erica", "Tom", "Lina"]),     # paid by Tom: not in the report
        rec(11, "2025-12-31", "expense", 999, "EUR", "food"),   # other year
    ]


class CheckInputTest(unittest.TestCase):
    def test_check_month(self):
        self.assertEqual(analysis.check_month(" 2026-10 "), "2026-10")
        for bad in ["10/2026", "2026-13", "2026-00", "2026-1", "2026", "", "abc"]:
            with self.assertRaises(ValueError, msg=bad) as ctx:
                analysis.check_month(bad)
            self.assertEqual(str(ctx.exception), "month must be YYYY-MM, e.g. 2026-10")

    def test_check_year(self):
        self.assertEqual(analysis.check_year("2026"), 2026)
        for bad in ["26", "20267", "year", "", "-2026"]:
            with self.assertRaises(ValueError, msg=bad):
                analysis.check_year(bad)


@unittest.skipUnless(HAVE_LIBS, "pandas and matplotlib are not installed")
class YearlyReportTest(unittest.TestCase):
    def test_plan_example(self):
        table = analysis.yearly_report(plan_year(), 2026, CONFIG)
        self.assertEqual(list(table.index), ["2026-09", "2026-10"])
        self.assertEqual(list(table.columns), ["income", "expense", "balance"])
        self.assertEqual(table.loc["2026-09"].tolist(), [500.0, 410.2, 89.8])
        self.assertEqual(table.loc["2026-10"].tolist(), [500.0, 363.3, 136.7])
        self.assertEqual(analysis.yearly_totals(table),
                         {"income": 1000.0, "expense": 773.5, "balance": 226.5})

    def test_text_is_exactly_the_plan_example(self):
        table = analysis.yearly_report(plan_year(), 2026, CONFIG)
        self.assertEqual(analysis.format_yearly_table(table, 2026), "\n".join([
            "=== Report for 2026 (in EUR) ===",
            "Month     Income   Expense   Balance",
            "2026-09   500.00    410.20     89.80",
            "2026-10   500.00    363.30    136.70",
            "Total    1000.00    773.50    226.50",
        ]))

    def test_every_month_agrees_with_the_monthly_report(self):
        records = plan_year()
        table = analysis.yearly_report(records, 2026, CONFIG)
        for month, row in table.iterrows():
            report = stats.monthly_report(records, month, CONFIG)
            self.assertEqual(row["income"], report["income"])
            self.assertEqual(row["expense"], report["expense"])
            self.assertEqual(row["balance"], report["balance"])

    def test_month_without_record_between_two_others_shows_zeros(self):
        records = [rec(1, "2026-01-05", "expense", 10, "EUR", "food"),
                   rec(2, "2026-03-05", "income", 20, "EUR", "gift")]
        table = analysis.yearly_report(records, 2026, CONFIG)
        self.assertEqual(list(table.index), ["2026-01", "2026-02", "2026-03"])
        self.assertEqual(table.loc["2026-02"].tolist(), [0.0, 0.0, 0.0])

    def test_year_without_record_is_empty(self):
        table = analysis.yearly_report(plan_year(), 2030, CONFIG)
        self.assertTrue(table.empty)
        self.assertIn("No records in 2030.", analysis.format_yearly_table(table, 2030))
        self.assertEqual(analysis.yearly_report([], 2026, CONFIG).shape[0], 0)

    def test_the_other_year_is_not_mixed_in(self):
        table = analysis.yearly_report(plan_year(), 2025, CONFIG)
        self.assertEqual(table.loc["2025-12"].tolist(), [0.0, 999.0, -999.0])


@unittest.skipUnless(HAVE_LIBS, "pandas and matplotlib are not installed")
class ChartTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = os.path.join(self.tmp.name, "reports")   # does not exist yet

    def tearDown(self):
        self.tmp.cleanup()

    def assert_png(self, path):
        self.assertTrue(os.path.isfile(path), path)
        with open(path, "rb") as f:
            self.assertEqual(f.read(8), PNG)
        self.assertGreater(os.path.getsize(path), 2000)

    def test_pie_chart_is_written_and_the_folder_is_created(self):
        path = analysis.save_pie_chart(plan_year(), "2026-10", CONFIG, self.out)
        self.assertEqual(path, os.path.join(self.out, "2026-10_categories.png"))
        self.assert_png(path)

    def test_pie_chart_errors(self):
        with self.assertRaisesRegex(ValueError, "no expenses in 2026-01"):
            analysis.save_pie_chart(plan_year(), "2026-01", CONFIG, self.out)
        with self.assertRaisesRegex(ValueError, "month must be YYYY-MM"):
            analysis.save_pie_chart(plan_year(), "10/2026", CONFIG, self.out)
        self.assertFalse(os.path.exists(self.out))   # nothing written on error

    def test_line_chart_is_written(self):
        path = analysis.save_line_chart(plan_year(), 2026, CONFIG, self.out)
        self.assertEqual(path, os.path.join(self.out, "2026_monthly.png"))
        self.assert_png(path)

    def test_line_chart_with_one_month_only(self):
        records = [rec(1, "2026-05-05", "expense", 10, "EUR", "food")]
        self.assert_png(analysis.save_line_chart(records, 2026, CONFIG, self.out))

    def test_line_chart_of_an_empty_year(self):
        with self.assertRaisesRegex(ValueError, "no records in 2030"):
            analysis.save_line_chart(plan_year(), 2030, CONFIG, self.out)

    def test_figures_are_closed(self):
        import matplotlib.pyplot as plt
        analysis.save_pie_chart(plan_year(), "2026-10", CONFIG, self.out)
        analysis.save_line_chart(plan_year(), 2026, CONFIG, self.out)
        self.assertEqual(plt.get_fignums(), [])

    def test_unwritable_folder_gives_storage_error_and_closes_the_figure(self):
        import matplotlib.pyplot as plt
        blocker = os.path.join(self.tmp.name, "file.txt")
        with open(blocker, "w") as f:
            f.write("x")
        with self.assertRaises(StorageError):   # out_dir is a file, not a folder
            analysis.save_pie_chart(plan_year(), "2026-10", CONFIG, blocker)
        self.assertEqual(plt.get_fignums(), [])


class MissingLibraryTest(unittest.TestCase):
    def test_clear_message_when_matplotlib_is_not_installed(self):
        with mock.patch.dict(sys.modules, {"matplotlib": None, "matplotlib.pyplot": None}):
            with self.assertRaisesRegex(RuntimeError, "matplotlib is needed"):
                analysis.save_pie_chart(plan_year(), "2026-10", CONFIG)

    def test_clear_message_when_pandas_is_not_installed(self):
        with mock.patch.dict(sys.modules, {"pandas": None}):
            with self.assertRaisesRegex(RuntimeError, "pandas is needed"):
                analysis.yearly_report(plan_year(), 2026, CONFIG)


if __name__ == "__main__":
    unittest.main()
