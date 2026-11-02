"""Unit tests for stats.py. Run from the V1 folder:
    python -m unittest test_stats -v
"""

import unittest

import stats
from storage import DEFAULT_CONFIG

RATES = DEFAULT_CONFIG["rates_to_eur"]


class ToEurTest(unittest.TestCase):
    """to_eur: convert to euros with 2 decimals."""

    def test_eur_stays_the_same(self):
        self.assertEqual(stats.to_eur(13.8, "EUR", RATES), 13.8)

    def test_cny_example_of_the_plan(self):
        # 150 CNY x 0.13 = 19.50 EUR (V1 monthly report example).
        self.assertEqual(stats.to_eur(150, "CNY", RATES), 19.5)

    def test_every_currency(self):
        self.assertEqual(stats.to_eur(100, "USD", RATES), 92.0)
        self.assertEqual(stats.to_eur(100, "GBP", RATES), 117.0)

    def test_half_cent_is_rounded_up(self):
        # 12.50 x 0.13 = 1.625 -> 1.63 (round() on a float would give 1.62).
        self.assertEqual(stats.to_eur(12.5, "CNY", RATES), 1.63)

    def test_result_has_two_decimals(self):
        self.assertEqual(stats.to_eur(33.33, "USD", RATES), 30.66)

    def test_unknown_currency_raises_value_error(self):
        with self.assertRaises(ValueError):
            stats.to_eur(10, "JPY", RATES)


if __name__ == "__main__":
    unittest.main()
