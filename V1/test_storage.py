"""Unit tests for storage.py. Run from the V1 folder:
    python -m unittest test_storage -v
"""

import json
import os
import tempfile
import unittest
from decimal import Decimal
from unittest.mock import patch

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
    """load_config: read config.json, never crash, warn about defaults."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "config.json")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, data):
        """Write ``data`` (a dict, or raw text) to the test config file."""
        text = data if isinstance(data, str) else json.dumps(data)
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(text)

    def load_with_warnings(self):
        """Return (config, warning messages) for the test config file."""
        with self.assertLogs(storage.logger, "WARNING") as logs:
            config = storage.load_config(self.path)
        return config, " ".join(logs.output)

    def test_valid_file_is_used_without_warning(self):
        self.write({"user_name": "Leo", "base_currency": "EUR",
                    "rates_to_eur": {"EUR": 1, "CNY": 0.14, "USD": 0.9, "GBP": 1.2},
                    "monthly_budget": {"food": 250, "rent": 600}})
        with patch.object(storage.logger, "warning") as warning:
            config = storage.load_config(self.path)
        warning.assert_not_called()
        self.assertEqual(config["user_name"], "Leo")
        self.assertEqual(config["rates_to_eur"]["CNY"], 0.14)
        self.assertEqual(config["monthly_budget"], {"food": 250.0, "rent": 600.0})

    def test_project_config_file_is_valid(self):
        # The config.json shipped with V1 must load without any warning.
        with patch.object(storage.logger, "warning") as warning:
            config = storage.load_config()
        warning.assert_not_called()
        self.assertEqual(config, storage.DEFAULT_CONFIG)

    def test_missing_file_gives_defaults(self):
        config, warnings = self.load_with_warnings()
        self.assertEqual(config, storage.DEFAULT_CONFIG)
        self.assertIn("not found", warnings)

    def test_invalid_json_gives_defaults(self):
        self.write('{"user_name": "Erica",}')
        config, warnings = self.load_with_warnings()
        self.assertEqual(config, storage.DEFAULT_CONFIG)
        self.assertIn("Cannot read", warnings)

    def test_not_an_object_gives_defaults(self):
        self.write("[1, 2, 3]")
        config, _ = self.load_with_warnings()
        self.assertEqual(config, storage.DEFAULT_CONFIG)

    def test_result_is_a_copy_of_the_defaults(self):
        config, _ = self.load_with_warnings()
        config["rates_to_eur"]["CNY"] = 99
        self.assertEqual(storage.DEFAULT_CONFIG["rates_to_eur"]["CNY"], 0.13)

    def test_only_the_wrong_values_are_replaced(self):
        self.write({"user_name": "  ",
                    "rates_to_eur": {"EUR": 1, "CNY": -1, "USD": "0.9",
                                     "GBP": 1.2, "JPY": 0.006},
                    "monthly_budget": {"food": "lots", "leisure": 100,
                                       "shopping": 0, "fod": 50}})
        config, warnings = self.load_with_warnings()
        self.assertEqual(config["user_name"], "Erica")
        self.assertEqual(config["rates_to_eur"],
                         {"EUR": 1.0, "CNY": 0.13, "USD": 0.92, "GBP": 1.2})
        # food: default kept; shopping: no default, so no budget; fod: typo.
        self.assertEqual(config["monthly_budget"], {"food": 300.0, "leisure": 100.0})
        for word in ("user_name", "CNY", "USD", "JPY", "food", "shopping", "fod"):
            self.assertIn(word, warnings)

    def test_missing_keys_and_currencies_use_defaults(self):
        self.write({"rates_to_eur": {"EUR": 1, "CNY": 0.14}})
        config, warnings = self.load_with_warnings()
        self.assertEqual(config["user_name"], "Erica")
        self.assertEqual(config["rates_to_eur"]["CNY"], 0.14)
        self.assertEqual(config["rates_to_eur"]["GBP"], 1.17)
        self.assertEqual(config["monthly_budget"], storage.DEFAULT_CONFIG["monthly_budget"])
        self.assertIn("no rate for GBP", warnings)

    def test_inf_nan_and_booleans_are_not_rates(self):
        self.write('{"rates_to_eur": {"EUR": 1, "CNY": Infinity, "USD": NaN, "GBP": true}}')
        config, _ = self.load_with_warnings()
        self.assertEqual(config["rates_to_eur"], storage.DEFAULT_CONFIG["rates_to_eur"])

    def test_eur_rate_and_base_currency_stay_eur(self):
        self.write({"base_currency": "CNY",
                    "rates_to_eur": {"EUR": 2, "CNY": 0.13, "USD": 0.92, "GBP": 1.17}})
        config, warnings = self.load_with_warnings()
        self.assertEqual(config["base_currency"], "EUR")
        self.assertEqual(config["rates_to_eur"]["EUR"], 1.0)
        self.assertIn("base_currency", warnings)

    def test_file_saved_with_bom_is_read(self):
        with open(self.path, "w", encoding="utf-8-sig") as f:
            json.dump({"user_name": "Mia"}, f)
        config, _ = self.load_with_warnings()  # warns: other keys missing
        self.assertEqual(config["user_name"], "Mia")


if __name__ == "__main__":
    unittest.main()
