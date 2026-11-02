"""Automatic tests for main.py.

Each test pretends to be the user: it gives main.py a list of answers
instead of typing them, then checks what the function returned.

Run all tests (from the V0 folder):
    python -m unittest test_main -v
"""

import io
import unittest
from contextlib import redirect_stdout
from datetime import date
from unittest.mock import patch

import main
from models import Record


def run(func, answers, *args):
    """Call ``func(*args)`` as if the user typed ``answers`` one by one.

    Return (result, printed_text). Everything the function prints is
    captured in ``printed_text`` instead of being shown on screen.
    """
    screen = io.StringIO()
    with patch("builtins.input", side_effect=answers), redirect_stdout(screen):
        result = func(*args)
    return result, screen.getvalue()


def make_records():
    """Return two fresh test records (a new list for every test)."""
    return [
        Record(id=1, date=date(2026, 10, 14), type="expense", amount=12.5,
               currency="EUR", category="food", payer="Erica",
               participants=["Erica"], note="lunch"),
        Record(id=2, date=date(2026, 10, 15), type="income", amount=500,
               currency="EUR", category="salary", payer="Erica",
               participants=["Erica"], note="part-time job"),
    ]


class TestAskOption(unittest.TestCase):
    """ask_option: choose from a numbered list."""

    def test_valid_number(self):
        result, _ = run(main.ask_option, ["2"], "Currency", ["EUR", "CNY"])
        self.assertEqual(result, "CNY")

    def test_wrong_answers_then_valid(self):
        result, screen = run(main.ask_option, ["abc", "0", "9", "1"],
                             "Currency", ["EUR", "CNY"])
        self.assertEqual(result, "EUR")
        self.assertIn("Please enter a valid number.", screen)
        self.assertIn("Invalid choice", screen)


class TestAskAmount(unittest.TestCase):
    """ask_amount: a positive number."""

    def test_valid_amount(self):
        result, _ = run(main.ask_amount, ["12.5"], "Amount")
        self.assertEqual(result, 12.5)

    def test_text_negative_zero_then_valid(self):
        result, screen = run(main.ask_amount, ["abc", "-5", "0", "60"], "Amount")
        self.assertEqual(result, 60)
        self.assertIn("Please enter a valid number.", screen)
        self.assertIn("Please enter a positive number.", screen)

    def test_inf_and_nan_are_refused(self):
        result, _ = run(main.ask_amount, ["inf", "nan", "5"], "Amount")
        self.assertEqual(result, 5)

    def test_too_small_amount_is_refused(self):
        # 0.004 rounds to 0.00, which models.py would refuse.
        result, _ = run(main.ask_amount, ["0.004", "1"], "Amount")
        self.assertEqual(result, 1)


class TestAskDate(unittest.TestCase):
    """ask_date: YYYY-MM-DD, Enter means today."""

    def test_enter_means_today(self):
        result, _ = run(main.ask_date, [""], "Date")
        self.assertEqual(result, date.today())

    def test_wrong_format_then_valid(self):
        result, screen = run(main.ask_date, ["15/10/2026", "2026-02-31", "2026-10-15"],
                             "Date")
        self.assertEqual(result, date(2026, 10, 15))
        self.assertIn("YYYY-MM-DD", screen)


class TestAskParticipants(unittest.TestCase):
    """ask_participants: names separated by ';'."""

    def test_enter_keeps_default(self):
        result, _ = run(main.ask_participants, [""], ["Erica"])
        self.assertEqual(result, ["Erica"])

    def test_several_names_with_spaces(self):
        result, _ = run(main.ask_participants, ["Erica; Tom ;Lina"], ["Erica"])
        self.assertEqual(result, ["Erica", "Tom", "Lina"])

    def test_only_separators_asks_again(self):
        result, screen = run(main.ask_participants, [";", "Tom"], ["Erica"])
        self.assertEqual(result, ["Tom"])
        self.assertIn("Please enter at least one name.", screen)


class TestAskRecordId(unittest.TestCase):
    """ask_record_id: pick an existing record."""

    def test_unknown_id_then_valid(self):
        records = make_records()
        result, screen = run(main.ask_record_id, ["abc", "9", "2"], records, "Record ID")
        self.assertIs(result, records[1])
        self.assertIn("Record #9 not found.", screen)

    def test_no_records_returns_none(self):
        result, screen = run(main.ask_record_id, [], [], "Record ID")
        self.assertIsNone(result)
        self.assertIn("No records yet.", screen)


class TestAskRecord(unittest.TestCase):
    """ask_record: the whole 'add a record' dialogue."""

    def test_shared_dinner(self):
        answers = ["1",                 # type: expense
                   "60",                # amount
                   "1",                 # currency: EUR
                   "1",                 # category: food
                   "dinner",            # note
                   "2026-10-15",        # date
                   "",                  # payer: Enter = Erica
                   "Erica;Tom;Lina"]    # participants
        record, _ = run(main.ask_record, answers, 3)
        self.assertEqual(record.id, 3)
        self.assertEqual(record.type, "expense")
        self.assertEqual(record.amount, 60)
        self.assertEqual(record.category, "food")
        self.assertEqual(record.date, date(2026, 10, 15))
        self.assertEqual(record.payer, "Erica")
        self.assertEqual(record.participants, ["Erica", "Tom", "Lina"])

    def test_income_uses_income_categories(self):
        answers = ["2", "500", "1", "1", "job", "", "", ""]
        record, _ = run(main.ask_record, answers, 1)
        self.assertEqual(record.type, "income")
        self.assertEqual(record.category, "salary")


class TestListRecords(unittest.TestCase):
    """list_records: table sorted by date + totals per currency."""

    def test_empty_list(self):
        _, screen = run(main.list_records, [], [])
        self.assertIn("No records yet.", screen)

    def test_sorted_and_totals(self):
        records = make_records()
        records.append(Record(id=3, date=date(2026, 10, 1), type="expense",
                              amount=150, currency="CNY", category="shopping",
                              payer="Erica", participants=["Erica"], note="gift"))
        _, screen = run(main.list_records, [], records)
        # id 3 (1 Oct) must come before id 1 (14 Oct).
        self.assertLess(screen.index("gift"), screen.index("lunch"))
        self.assertIn("500.00 EUR", screen)
        self.assertIn("12.50 EUR | 150.00 CNY", screen)


class TestDeleteRecord(unittest.TestCase):
    """delete_record: remove only after confirmation."""

    def test_yes_deletes(self):
        records = make_records()
        run(main.delete_record, ["y"], records, records[0])
        self.assertEqual([r.id for r in records], [2])

    def test_no_keeps(self):
        records = make_records()
        run(main.delete_record, ["n"], records, records[0])
        self.assertEqual([r.id for r in records], [1, 2])


class TestEditRecord(unittest.TestCase):
    """edit_record: change one field, keep the rest."""

    def test_edit_amount(self):
        records = make_records()
        run(main.edit_record, ["2", "13.8"], records, records[0])
        self.assertEqual(records[0].amount, 13.8)
        self.assertEqual(records[0].note, "lunch")     # unchanged
        self.assertEqual(len(records), 2)               # nothing added

    def test_edit_type_also_changes_category(self):
        records = make_records()
        run(main.edit_record, ["1", "2", "1"], records, records[0])
        self.assertEqual(records[0].type, "income")
        self.assertEqual(records[0].category, "salary")

    def test_enter_keeps_payer(self):
        records = make_records()
        run(main.edit_record, ["7", ""], records, records[0])
        self.assertEqual(records[0].payer, "Erica")


class TestManageRecord(unittest.TestCase):
    """manage_record: pick a record, then delete / edit / cancel."""

    def test_cancel_changes_nothing(self):
        records = make_records()
        run(main.manage_record, ["1", "3"], records)
        self.assertEqual([r.id for r in records], [1, 2])

    def test_delete_through_menu(self):
        records = make_records()
        run(main.manage_record, ["2", "1", "y"], records)
        self.assertEqual([r.id for r in records], [1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
