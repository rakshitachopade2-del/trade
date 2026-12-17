"""Fixture checks for the fictional opening walkthrough, without live or historical data."""

from datetime import date, time
import unittest

from backend.app.condition_examples import CASES, SOURCE, example

DAY = date(2026, 1, 5)


class ConditionExampleTests(unittest.TestCase):
    def test_dated_fictional_inputs_never_include_the_benchmark_in_the_universe(self):
        other = date(2026, 1, 6)
        for case in CASES:
            with self.subTest(case=case):
                inputs = example(case, other)
                self.assertEqual(inputs, example(case, other))
                review, benchmark, index, prior = inputs
                self.assertEqual((benchmark.kind, benchmark.source), ("benchmark", SOURCE))
                self.assertTrue(SOURCE.startswith("SYNTHETIC"))
                for snapshot, count, cutoff in ((review.shortlist.snapshot, 2, time(9, 26)),
                                                 (review.snapshot, 3, time(9, 31))):
                    self.assertEqual((snapshot.as_of.date(), snapshot.as_of.time()), (other, cutoff))
                    names = {s.instrument.symbol for s in snapshot.stocks}
                    self.assertEqual(len(names), 8)
                    self.assertNotIn(benchmark.symbol, names)
                    for stock in snapshot.stocks:
                        self.assertEqual(len(stock.bars), count)
                        self.assertEqual(stock.listing.source, SOURCE)
                        self.assertTrue(all(b.source == SOURCE and b.bar_end <= b.available_at <= snapshot.as_of
                                            for b in stock.bars))
                if case == "missing":
                    self.assertEqual((index, prior), ((), {}))
                else:
                    self.assertEqual(len(index), 3)
                    self.assertTrue(all(b.symbol == benchmark.symbol and b.source == SOURCE and
                                        b.bar_end <= b.available_at <= review.snapshot.as_of for b in index))
                    self.assertEqual(set(prior), names | {benchmark.symbol})

    def test_price_paths_include_both_selection_sides_and_two_gap_outcomes(self):
        for case, kept in (("uptrend", "DEMO_A0"), ("downtrend", "DEMO_A0"),
                           ("reversal", "DEMO_A0"), ("continuation", "DEMO_B0")):
            review, *_ = example(case, DAY)
            self.assertEqual(len(review.shortlist.picks), 2)
            self.assertEqual(review.confirmed, (kept,))
        for case, residual in (("gap_fade", 1), ("gap_fill", 0)):
            review, _, _, prior = example(case, DAY)
            bars = review.snapshot.stocks[0].bars
            self.assertEqual(bars[0].open - prior["DEMO_A0"], 2)
            self.assertEqual(bars[-1].close - prior["DEMO_A0"], residual)
        with self.assertRaises(ValueError):
            example("unrecognized", DAY)
