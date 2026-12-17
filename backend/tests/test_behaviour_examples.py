"""Fixture checks for the fictional stock behaviour walkthrough."""

from collections import Counter, defaultdict
from datetime import date, datetime, time
from statistics import median
import unittest

from backend.app.behaviour_examples import DAYS, NAMES, SOURCE, later, opening
from backend.app.loader import IST
from backend.app.relative_moves import close_return_pct
from backend.app.sector_pullback import STEP


class BehaviourExamplesTests(unittest.TestCase):
    def test_fictional_listing_and_price_coverage_at_each_cutoff(self):
        self.assertTrue(SOURCE.startswith("SYNTHETIC"))
        self.assertEqual(len(DAYS), 61)
        self.assertEqual(tuple(sorted(set(DAYS))), DAYS)
        self.assertEqual(DAYS[-1], date(2026, 12, 16))
        self.assertEqual(later(DAYS[-1]), ())
        coverage = Counter()
        for day in DAYS:
            snapshot = opening(day)
            self.assertEqual(snapshot.as_of, datetime.combine(day, time(9, 31), IST))
            self.assertEqual(set(Counter(s.instrument.sector for s in snapshot.stocks).values()), {4})
            self.assertEqual(len({s.instrument.symbol for s in snapshot.stocks}), 16)
            after = defaultdict(list)
            for bar in later(day):
                after[bar.symbol].append(bar)
            for stock in snapshot.stocks:
                symbol = stock.instrument.symbol
                self.assertEqual((stock.instrument.source, stock.listing.source), (SOURCE, SOURCE))
                if stock.listing.status != "eligible":
                    self.assertEqual(symbol, "DEMO_NEW")
                    self.assertFalse(stock.bars)
                    self.assertNotIn(symbol, after)
                    continue
                self.assertEqual(len(stock.bars), 3)
                for i, bar in enumerate(stock.bars):
                    self.assertEqual(bar.bar_start, datetime.combine(day, time(9, 15), IST) + i * STEP)
                    self.assertTrue(bar.bar_end <= bar.available_at <= snapshot.as_of)
                    self.assertEqual(bar.source, SOURCE)
                if symbol in NAMES and day < DAYS[-1]:
                    coverage[symbol] += 1
                    self.assertEqual(len(after[symbol]), 6)
                    self.assertEqual(after[symbol][0].bar_start.time(), time(9, 35))
                    self.assertEqual(after[symbol][-1].bar_end.time(), time(10, 5))
                    self.assertTrue(all(b.source == SOURCE and b.available_at >= b.bar_end for b in after[symbol]))
        self.assertEqual(coverage, {s: 8 if s == "DEMO_NEW" else 60 for s in NAMES})

    def test_equal_magnitude_current_moves_against_different_synthetic_histories(self):
        moves = defaultdict(list)
        for day in DAYS:
            for stock in opening(day).stocks:
                if stock.instrument.symbol in NAMES and stock.bars:
                    moves[stock.instrument.symbol].append(close_return_pct(stock.bars[0].open, stock.bars[-1].close))
        self.assertEqual([moves[s][-1] for s in NAMES], [3, 3, -3, 3])
        steady, swift = (sorted(map(abs, moves[s][:-1])) for s in ("DEMO_STEADY", "DEMO_SWIFT"))
        self.assertLess(median(steady), 0.8)
        self.assertGreater(median(swift), 1.4)
        self.assertLess(steady[53], 3)
        self.assertGreater(swift[53], 3)
        self.assertEqual([sum(2.25 <= m <= 3.75 for m in moves[s][:-1])
                          for s in ("DEMO_STEADY", "DEMO_SWIFT")], [3, 12])
        self.assertEqual(sum(-3.75 <= m <= -2.25 for m in moves["DEMO_FALL"][:-1]), 4)
