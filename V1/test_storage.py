"""Unit tests for storage.py. Run from the V1 folder:
    python -m unittest test_storage -v
"""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from decimal import Decimal

from models import Record
import storage


def make_record(rid=1, amount="12.50", note="lunch"):
    """Build a valid Record through the CSV-row path used by storage."""
    return Record.from_row({
        "id": str(rid), "date": "2026-10-14", "type": "expense",
        "amount": amount, "currency": "EUR", "category": "food",
        "note": note, "payer": "Erica",
        "participants": "Erica;Tom",
    })


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "data", "records.csv")

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_file_gives_empty_list(self):
        self.assertEqual(storage.load_records(self.path), [])

    def test_round_trip_keeps_everything(self):
        original = [make_record(1, "12.50"), make_record(2, "0.10", "a, b \"c\" 午饭")]
        storage.save_records(original, self.path)
        loaded = storage.load_records(self.path)
        self.assertEqual(loaded, original)
        self.assertEqual(Decimal(loaded[1].to_row()["amount"]), Decimal("0.10"))

    def test_save_creates_folder_and_leaves_no_tmp_file(self):
        storage.save_records([make_record()], self.path)
        self.assertTrue(os.path.exists(self.path))
        self.assertFalse(os.path.exists(self.path + ".tmp"))

    def test_next_id(self):
        self.assertEqual(storage.next_id([]), 1)
        self.assertEqual(storage.next_id([make_record(1), make_record(5)]), 6)

    def test_find_by_id(self):
        records = [make_record(1), make_record(2)]
        self.assertEqual(storage.find_by_id(records, 2).id, 2)
        self.assertIsNone(storage.find_by_id(records, 9))

    def test_bad_row_raises_storage_error_with_line_number(self):
        storage.save_records([make_record()], self.path)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write("2,not-a-date,expense,5.00,EUR,food,x,Erica,Erica\n")
        with self.assertRaises(storage.StorageError) as ctx:
            storage.load_records(self.path)
        self.assertIn("line 3", str(ctx.exception))


class LoadConfigTest(unittest.TestCase):
    """load_config: use config.json, or the defaults when it is wrong."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "config.json")

    def tearDown(self):
        self.tmp.cleanup()

    def load(self, text=None):
        """Write ``text`` to the config file (if given), load it.

        Return (config, printed_text).
        """
        if text is not None:
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(text)
        screen = io.StringIO()
        with redirect_stdout(screen):
            config = storage.load_config(self.path)
        return config, screen.getvalue()

    def test_valid_file(self):
        config, screen = self.load(json.dumps({
            "user_name": "Leo", "base_currency": "EUR",
            "rates_to_eur": {"EUR": 1, "CNY": 0.14, "USD": 0.9, "GBP": 1.2},
            "monthly_budget": {"food": 250, "rent": 600}}))
        self.assertEqual(screen, "")
        self.assertEqual(config["user_name"], "Leo")
        self.assertEqual(config["rates_to_eur"]["CNY"], 0.14)
        self.assertEqual(config["monthly_budget"], {"food": 250, "rent": 600})

    def test_config_file_of_the_project(self):
        screen = io.StringIO()
        with redirect_stdout(screen):
            config = storage.load_config()
        self.assertEqual(screen.getvalue(), "")
        self.assertEqual(config, storage.DEFAULT_CONFIG)

    def test_missing_file(self):
        config, screen = self.load()
        self.assertEqual(config, storage.DEFAULT_CONFIG)
        self.assertIn("not found", screen)

    def test_invalid_json(self):
        config, screen = self.load('{"user_name": "Erica",}')
        self.assertEqual(config, storage.DEFAULT_CONFIG)
        self.assertIn("cannot read", screen)

    def test_wrong_values_use_defaults(self):
        config, screen = self.load(json.dumps({
            "user_name": "",
            "rates_to_eur": {"CNY": -1, "USD": "0.9", "GBP": 1.2},
            "monthly_budget": {"food": "a lot", "leisure": 100, "fod": 50}}))
        self.assertEqual(config["user_name"], "Erica")
        self.assertEqual(config["rates_to_eur"],
                         {"EUR": 1.0, "CNY": 0.13, "USD": 0.92, "GBP": 1.2})
        self.assertEqual(config["monthly_budget"], {"food": 300, "leisure": 100})
        for word in ("user_name", "CNY", "USD", "food", "fod"):
            self.assertIn(word, screen)

    def test_missing_keys_use_defaults(self):
        config, screen = self.load(json.dumps({"rates_to_eur": {"CNY": 0.14}}))
        self.assertEqual(config["rates_to_eur"]["CNY"], 0.14)
        self.assertEqual(config["rates_to_eur"]["GBP"], 1.17)
        self.assertEqual(config["monthly_budget"],
                         storage.DEFAULT_CONFIG["monthly_budget"])
        self.assertIn("GBP", screen)

if __name__ == "__main__":
    unittest.main()
