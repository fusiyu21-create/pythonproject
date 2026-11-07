"""Tests of the V1 menu (7 items) with scripted keyboard input.

Run from this folder: python -m unittest discover
The data file is a temporary one; config.json is the shipped one.
"""

import contextlib
import io
import os
import re
import tempfile
import unittest
from unittest import mock

import main
import storage


def add(rtype, amount, cur, cat, note, day, payer="", people=""):
    """Keyboard answers of menu option 1 (numbers pick from the lists)."""
    return ["1", str(rtype), amount, str(cur), str(cat), note, day, payer, people]


PLAN_MONTH = (
    add(1, "13.8", 1, 1, "lunch", "2026-10-14")
    + add(2, "500", 1, 1, "job", "2026-10-15")
    + add(1, "60", 1, 1, "dinner", "2026-10-15", people="Erica;Tom;Lina")
    + add(1, "150", 2, 4, "gift", "2026-10-15")
    + add(1, "30", 1, 2, "bus", "2026-10-16")
    + add(1, "45", 1, 5, "concert", "2026-10-20", "Tom", "Erica;Tom;Lina")
    + add(1, "240", 1, 1, "groceries", "2026-10-24")
)


class MenuV1Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "records.csv")
        patcher = mock.patch.object(main, "DATA_PATH", self.path)
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def run_menu(self, inputs):
        """Run the menu with scripted answers; return what was printed."""
        out = io.StringIO()
        with mock.patch("builtins.input", side_effect=inputs), \
                contextlib.redirect_stdout(out):
            main.main()
        return out.getvalue()

    def test_menu_has_seven_items(self):
        out = self.run_menu(["7"])
        for line in ["1. Add a record", "2. List all records", "3. Edit a record",
                     "4. Delete a record", "5. Monthly report", "6. AA split", "7. Quit"]:
            self.assertIn(line, out)
        self.assertIn("Goodbye!", out)

    def test_plan_example_report_and_aa_split(self):
        out = self.run_menu(PLAN_MONTH + ["5", "2026-10", "6", "7"])
        # budget warning after the groceries
        self.assertRegex(out, r"Warning: food budget exceeded (this month|in 2026-10) "
                              r"\(313\.80 / 300\.00 EUR\)\.")
        self.assertEqual(out.count("Warning: food"), 1)
        # monthly report
        self.assertIn("=== Report for 2026-10 (in EUR) ===", out)
        self.assertRegex(out, r"Income:\s+500\.00")
        self.assertRegex(out, r"Expense:\s+363\.30")
        self.assertRegex(out, r"Balance:\s+136\.70")
        self.assertRegex(out, r"food\s+313\.80\s+300\.00\s+OVER by 13\.80")
        self.assertRegex(out, r"shopping\s+19\.50\s+-\s+-")
        # AA split
        self.assertIn("Shared expenses: 2 (total 105.00 EUR)", out)
        self.assertRegex(out, r"Erica\s+60\.00\s+35\.00\s+\+25\.00\s+\(should receive\)")
        self.assertRegex(out, r"Lina\s+0\.00\s+35\.00\s+-35\.00\s+\(should pay\)")
        self.assertEqual(len(storage.load_records(self.path)), 7)

    def test_no_warning_below_budget_or_for_a_friends_expense(self):
        out = self.run_menu(add(1, "100", 1, 1, "food", "2026-10-01")
                            + add(1, "500", 1, 1, "big", "2026-10-02", payer="Tom")
                            + ["7"])
        self.assertNotIn("Warning", out)

    def test_edit_record_has_its_own_menu_item(self):
        out = self.run_menu(add(1, "12.5", 1, 1, "lunch", "2026-10-14")
                            + ["3", "1", "2", "13.8", "2", "7"])
        self.assertIn("Record ID to edit", out)
        self.assertIn("Updated: #1 2026-10-14 expense 13.80 EUR food lunch", out)
        self.assertEqual(storage.load_records(self.path)[0].amount, 13.8)

    def test_delete_record_asks_confirmation(self):
        first = add(1, "12.5", 1, 1, "lunch", "2026-10-14")
        out = self.run_menu(first + ["4", "1", "n", "7"])
        self.assertIn("Canceled.", out)
        self.assertEqual(len(storage.load_records(self.path)), 1)
        out = self.run_menu(["4", "9", "1", "y", "2", "7"])
        self.assertIn("Record #9 not found.", out)
        self.assertIn("Deleted.", out)
        self.assertEqual(storage.load_records(self.path), [])

    def test_empty_ledger_messages(self):
        out = self.run_menu(["3", "4", "6", "5", "2026-01", "7"])
        self.assertEqual(out.count("No records yet."), 2)
        self.assertIn("No shared expenses yet.", out)
        # an empty month still shows the budget table, with 0.00 spent
        self.assertRegex(out, r"Expense:\s+0\.00")
        self.assertRegex(out, r"food\s+0\.00\s+300\.00\s+OK")

    def test_empty_month_without_budgets(self):
        cfg = storage.load_config()
        cfg["monthly_budget"] = {}
        with mock.patch.object(main, "load_config", return_value=cfg):
            out = self.run_menu(["5", "2026-01", "7"])
        self.assertIn("No expenses this month.", out)

    def test_invalid_month_and_menu_choice_do_not_crash(self):
        out = self.run_menu(["5", "10/2026", "2026-13", "2026-10", "8", "7"])
        self.assertEqual(out.count("Please enter a valid month"), 2)
        self.assertIn("Invalid option. Please choose 1 to 7.", out)

    def test_default_user_name_comes_from_config(self):
        cfg = storage.load_config()
        cfg["user_name"] = "Mia"
        with mock.patch.object(main, "load_config", return_value=cfg):
            self.run_menu(add(1, "5", 1, 1, "x", "2026-10-01") + ["7"])
        saved = storage.load_records(self.path)[0]   # payer and participants: Enter
        self.assertEqual((saved.payer, saved.participants), ("Mia", ["Mia"]))


if __name__ == "__main__":
    unittest.main()
