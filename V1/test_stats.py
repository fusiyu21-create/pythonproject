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

    def test_usd_and_gbp(self):
        self.assertEqual(stats.to_eur(33.33, "USD", RATES), 30.66)
        self.assertEqual(stats.to_eur(100, "GBP", RATES), 117.0)

    def test_half_cent_is_rounded_up(self):
        # 0.50 x 1.17 = 0.585 -> 0.59 (round() on a float gives 0.58).
        self.assertEqual(stats.to_eur(0.5, "GBP", RATES), 0.59)
        self.assertEqual(stats.to_eur(12.5, "CNY", RATES), 1.63)

    def test_unknown_currency_raises_value_error(self):
        with self.assertRaises(ValueError):
            stats.to_eur(10, "JPY", RATES)


if __name__ == "__main__":
    unittest.main()
