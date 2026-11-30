"""Synthetic price sequences for chart feature regression tests."""

import math
import unittest

from backend.app.chart_patterns import chart_setup


class ChartPatternTests(unittest.TestCase):
    def test_touching_prior_levels_from_inside_confirms_both_indicators(self):
        for close, low, high, direction, rsi in (
            (90, 90, 130, "support", 0),
            (110, 70, 110, "resistance", 100),
        ):
            with self.subTest(direction=direction):
                result = chart_setup(high, low, [100] * 19 + [close])
                self.assertEqual(result["direction"], direction)
                self.assertEqual(result["level"], close)
                self.assertEqual(result["distance_fraction"], 0)
                self.assertEqual(result["distance_bucket"], 0)
                self.assertEqual(result["rsi"], rsi)
                self.assertTrue(result["bb_confirmed"])
                self.assertTrue(result["rsi_confirmed"])
                center = (1900 + close) / 20
                self.assertAlmostEqual(result["lower_band"], center - 2 * math.sqrt(4.75))
                self.assertAlmostEqual(result["upper_band"], center + 2 * math.sqrt(4.75))

    def test_price_must_be_approaching_from_the_correct_side(self):
        for previous, close in ((98, 101), (112, 109), (102, 102), (101, 102),
                                (109, 108), (101, 99), (108, 111), (104, 105)):
            with self.subTest(previous=previous, close=close):
                self.assertIsNone(chart_setup(110, 100, [105] * 18 + [previous, close]))

    def test_quarter_range_cutoff_and_decimal_price_buckets(self):
        for close, bucket in ((100.09, 0), (100.10, 1), (100.20, 2), (100.25, 2)):
            with self.subTest(close=close):
                result = chart_setup(101, 100, [100.5] * 19 + [close])
                self.assertEqual(result["distance_bucket"], bucket)
                self.assertAlmostEqual(result["distance_fraction"], close - 100)
        self.assertIsNone(chart_setup(101, 100, [100.5] * 19 + [100.26]))

    def test_only_last_twenty_closes_and_fourteen_changes_enter_indicators(self):
        window = [80, 70, 60, 50, 40] + [100, 102, 99, 101] + [101] * 10 + [100]
        result = chart_setup(120, 100, window)
        self.assertEqual(chart_setup(120, 100, [1000] + window), result)
        self.assertEqual(result["rsi"], 50)
        self.assertFalse(result["bb_confirmed"])
        self.assertFalse(result["rsi_confirmed"])

    def test_insufficient_history_and_flat_previous_session(self):
        self.assertIsNone(chart_setup(120, 100, [110] * 18 + [100]))
        self.assertIsNone(chart_setup(100, 100, [101] * 19 + [100]))

    def test_invalid_prices_fail_explicitly(self):
        for high, low, price in ((math.inf, 100, 105), (110, -1, 105), (110, 111, 105),
                                 (110, 100, math.nan), (110, 100, 0)):
            with self.subTest(high=high, low=low, price=price), self.assertRaises(ValueError):
                chart_setup(high, low, [105] * 19 + [price])
