# Tests for storage.load_config. Run from the V2 folder: python -m unittest discover tests

# load_config never raises and never returns a wrong value: every missing or
# invalid setting is replaced by its default, with a printed warning.


import contextlib
import io
import os
import tempfile
import unittest

import storage

VALID = """{
  "user_name": "Erica",
  "base_currency": "EUR",
  "rates_to_eur": {"EUR": 1.0, "CNY": 0.13, "USD": 0.92, "GBP": 1.17},
  "monthly_budget": {"food": 300, "transport": 40, "leisure": 80}
}"""


class LoadConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "config.json")

    def tearDown(self):
        self.tmp.cleanup()

    def load(self, text=None):
        """Write ``text`` as config.json (None = no file); return (config, printed)."""
        if text is not None:
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(text)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            config = storage.load_config(self.path)
        return config, out.getvalue()

    def test_valid_file_gives_no_warning(self):
        config, printed = self.load(VALID)
        self.assertEqual(printed, "")
        self.assertEqual(config["user_name"], "Erica")
        self.assertEqual(config["rates_to_eur"]["CNY"], 0.13)
        self.assertEqual(config["monthly_budget"],
                         {"food": 300.0, "transport": 40.0, "leisure": 80.0})

    def test_shipped_config_json_is_valid(self):
        if not os.path.exists(storage.CONFIG_PATH):
            self.skipTest("no config.json next to storage.py")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            storage.load_config()
        self.assertEqual(out.getvalue(), "")

    def test_missing_file_gives_defaults_and_warning(self):
        config, printed = self.load(None)
        self.assertEqual(config, storage.DEFAULT_CONFIG)
        self.assertIn("Warning", printed)

    def test_invalid_json_and_wrong_top_level_type(self):
        for text in ["{not json", "", "[1, 2]", "42"]:
            config, printed = self.load(text)
            self.assertEqual(config, storage.DEFAULT_CONFIG, msg=text)
            self.assertIn("Warning", printed, msg=text)

    def test_wrong_rates_are_replaced_one_by_one(self):
        config, printed = self.load(
            '{"user_name": "Erica", "rates_to_eur": {"CNY": -1, "USD": "abc", "EUR": 5}}')
        rates = config["rates_to_eur"]
        self.assertEqual(rates["EUR"], 1.0)          # EUR is always 1
        self.assertEqual(rates["CNY"], 0.13)         # negative -> default
        self.assertEqual(rates["USD"], 0.92)         # text -> default
        self.assertEqual(rates["GBP"], 1.17)         # missing -> default
        self.assertEqual(printed.count("Warning"), 4)  # CNY, USD, GBP, budgets

    def test_true_and_huge_numbers_are_not_valid_numbers(self):
        huge = "1" + "0" * 400
        config, _ = self.load(
            '{"user_name": "E", "rates_to_eur": {"CNY": true, "USD": %s},'
            ' "monthly_budget": {"food": true}}' % huge)
        self.assertEqual(config["rates_to_eur"]["CNY"], 0.13)
        self.assertEqual(config["rates_to_eur"]["USD"], 0.92)
        self.assertEqual(config["monthly_budget"], {"food": 300.0})

    def test_empty_user_name_uses_default(self):
        config, printed = self.load('{"user_name": "   "}')
        self.assertEqual(config["user_name"], "Erica")
        self.assertIn("user_name", printed)

    def test_budget_keeps_only_what_the_file_says(self):
        config, printed = self.load(
            '{"user_name": "E", "monthly_budget": {"food": 250, "transport": "x", "pizza": 5}}')
        # food ok; transport invalid -> default 40; unknown category ignored
        self.assertEqual(config["monthly_budget"], {"food": 250.0, "transport": 40.0})
        self.assertIn("pizza", printed)

    def test_base_currency_other_than_eur_is_refused(self):
        config, printed = self.load('{"user_name": "E", "base_currency": "USD"}')
        self.assertEqual(config["base_currency"], "EUR")
        self.assertIn("EUR", printed)

    def test_defaults_are_never_modified(self):
        before = repr(storage.DEFAULT_CONFIG)
        config, _ = self.load(VALID)
        config["monthly_budget"]["food"] = 1.0
        config["rates_to_eur"]["CNY"] = 9.9
        self.assertEqual(repr(storage.DEFAULT_CONFIG), before)


if __name__ == "__main__":
    unittest.main()
