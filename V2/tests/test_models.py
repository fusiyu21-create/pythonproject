"""Unit tests for models.py. Run from the V2 folder:
    python -m unittest discover tests -v
"""

import dataclasses
import unittest
from datetime import date

from models import Record


def make_record(**changes):
    """Return a valid Record; ``changes`` replace some of its values."""
    values = dict(id=1, date=date(2026, 10, 15), type="expense", amount=60,
                  currency="EUR", category="food", payer="Erica",
                  participants=["Erica", "Tom", "Lina"], note="dinner")
    values.update(changes)
    return Record(**values)


class RecordCheckTest(unittest.TestCase):
    """__post_init__: clean the values, refuse the wrong ones."""

    def test_values_are_cleaned(self):
        record = make_record(amount="12.499", payer=" Erica ",
                             participants=[" Tom", "", "Lina "], note=" x ")
        self.assertEqual(record.amount, 12.5)
        self.assertEqual(record.payer, "Erica")
        self.assertEqual(record.participants, ["Tom", "Lina"])
        self.assertEqual(record.note, "x")

    def test_wrong_values_raise_value_error(self):
        wrong = [
            dict(type="gift"),
            dict(amount=0),
            dict(amount=-5),
            dict(amount=0.004),            # rounds to 0.00
            dict(amount=float("inf")),
            dict(amount=float("nan")),
            dict(currency="JPY"),
            dict(category="salary"),       # an income category for an expense
            dict(payer="  "),
            dict(participants=["", " "]),
        ]
        for changes in wrong:
            with self.assertRaises(ValueError, msg=changes):
                make_record(**changes)

    def test_income_uses_income_categories(self):
        record = make_record(type="income", category="salary")
        self.assertEqual(record.category, "salary")

    def test_replace_checks_again(self):
        # main.py edits a record with dataclasses.replace.
        with self.assertRaises(ValueError):
            dataclasses.replace(make_record(), amount=-1)


class RecordCsvTest(unittest.TestCase):
    """to_row / from_row: one row of records.csv."""

    def test_to_row(self):
        row = make_record(amount=12.5).to_row()
        self.assertEqual(row["id"], "1")
        self.assertEqual(row["date"], "2026-10-15")
        self.assertEqual(row["amount"], "12.50")
        self.assertEqual(row["participants"], "Erica;Tom;Lina")

    def test_round_trip(self):
        record = make_record()
        self.assertEqual(Record.from_row(record.to_row()), record)

    def test_bad_row_raises_value_error(self):
        row = make_record().to_row()
        row["date"] = "15/10/2026"
        with self.assertRaises(ValueError):
            Record.from_row(row)

    def test_str(self):
        self.assertEqual(str(make_record()),
                         "#1 2026-10-15 expense 60.00 EUR food dinner")


if __name__ == "__main__":
    unittest.main()
