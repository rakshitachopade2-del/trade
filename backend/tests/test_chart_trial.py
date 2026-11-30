"""Synthetic fixtures for timing, shortlist order and delayed outcome checks."""

import unittest
from dataclasses import replace
from datetime import datetime, timedelta

from backend.app.chart_trial import LAG, STEP, archive_bar, interval_bars, rank_scan, score_scans
from backend.app.loader import IST
from backend.app.models import Bar, Eligibility


PRIOR_OPEN = datetime(2025, 10, 10, 9, 15, tzinfo=IST)
SESSION_OPEN = datetime(2025, 10, 13, 9, 15, tzinfo=IST)
CUTOFF = SESSION_OPEN.replace(hour=11, minute=0)
SOURCE = "Synthetic research fixture"


def candle(symbol, start, close, low=None, high=None):
    return Bar(symbol, start, start + STEP, start + STEP + LAG, close,
               high if high is not None else close, low if low is not None else close,
               close, 1, SOURCE)


class ChartTrialTests(unittest.TestCase):
    def setUp(self):
        self.index = {}
        self.members = []
        # The nearest chart has choppy closes. INFY has a final drop with both
        # confirmations. TCS approaches resistance with rising closes and RSI alone.
        closes_by_symbol = {
            "HDFCBANK": [110] + [100, 110] * 8 + [100, 105, 102, 100.2],
            "INFY": [110] * 20 + [101.7],
            "TCS": [100] + list(range(100, 120)),
        }
        for symbol, closes in closes_by_symbol.items():
            self.members.append(Eligibility(symbol, "eligible", PRIOR_OPEN, None, PRIOR_OPEN, SOURCE))
            for i in range(75):
                start = PRIOR_OPEN + i * STEP
                self.index[symbol, start] = candle(symbol, start, 110, low=100, high=120)
            for i, close in enumerate(closes):
                start = SESSION_OPEN + i * STEP
                self.index[symbol, start] = candle(symbol, start, close)

    def scan(self, actions=()):
        return rank_scan(self.index, self.members, actions, PRIOR_OPEN.date(), CUTOFF)

    def test_archive_latency_and_explicit_timestamps(self):
        row = {"symbol": "INFY", "bar_start": (CUTOFF - STEP).isoformat(),
               "bar_end": CUTOFF.isoformat(), "open": "104", "high": "106",
               "low": "103", "close": "105", "volume": "15", "source": SOURCE}
        self.assertEqual(archive_bar(row).available_at, CUTOFF + timedelta(minutes=1))
        observed = CUTOFF + timedelta(minutes=6)
        recorded = archive_bar({**row, "available_at": observed.isoformat()})
        self.assertEqual((recorded.available_at, recorded.source), (observed, SOURCE))
        with self.assertRaises(ValueError):
            archive_bar({**row, "available_at": (CUTOFF - timedelta(seconds=1)).isoformat()})

    def test_indicator_order_distance_baseline_and_direction(self):
        scan = self.scan()
        self.assertEqual(scan["distance_order"], ["HDFCBANK", "TCS", "INFY"])
        self.assertEqual([(r["symbol"], r["direction"], r["bb_confirmed"], r["rsi_confirmed"])
                          for r in scan["ranked"]],
                         [("INFY", "support", True, True), ("TCS", "resistance", False, True),
                          ("HDFCBANK", "support", False, False)])
        self.assertEqual(scan["coverage"]["ICICIBANK"], "eligibility_unknown")

    def test_later_prices_membership_and_notice_cannot_rewrite_scan(self):
        observed = self.scan()
        for symbol in ("INFY", "HDFCBANK", "TCS"):
            self.index[symbol, CUTOFF] = candle(symbol, CUTOFF, 750)
        self.members.append(Eligibility("INFY", "ineligible", PRIOR_OPEN, None,
                                        CUTOFF + LAG + STEP, SOURCE))
        action = ("INFY", CUTOFF.date(), (CUTOFF + timedelta(days=1)).date(), SOURCE)
        self.assertEqual(self.scan([action]), observed)

    def test_exact_availability_and_prior_session_continuity(self):
        key = ("INFY", CUTOFF - STEP)
        as_of = CUTOFF + LAG
        self.assertEqual(interval_bars(self.index, "INFY", key[1], CUTOFF, as_of), [self.index[key]])
        self.index[key] = replace(self.index[key], available_at=as_of + timedelta(microseconds=1))
        self.assertIsNone(interval_bars(self.index, "INFY", key[1], CUTOFF, as_of))
        del self.index["TCS", PRIOR_OPEN + 7 * STEP]
        scan = self.scan()
        self.assertEqual(scan["coverage"]["INFY"], "missing_or_late_bars")
        self.assertEqual(scan["coverage"]["TCS"], "missing_or_late_bars")
        self.assertEqual([r["symbol"] for r in scan["ranked"]], ["HDFCBANK"])

    def test_delayed_six_bar_outcomes_and_unavailable_labels(self):
        scan = self.scan()
        for symbol in ("INFY", "HDFCBANK"):
            for i in range(8):
                start = CUTOFF + i * STEP
                # Both touch before/after the evaluation window. Only INFY
                # touches during the last included five-minute bar.
                low = 100 if i in (0, 7) or (symbol == "INFY" and i == 6) else 105
                self.index[symbol, start] = candle(symbol, start, 106, low=low)
        outcomes, summary = score_scans([scan], self.index)
        outcome = outcomes[0]
        self.assertEqual(outcome["window_start"], (CUTOFF + STEP).isoformat())
        self.assertEqual(outcome["window_end"], (CUTOFF + 7 * STEP).isoformat())
        self.assertIs(outcome["indicators"]["level_visited"], True)
        self.assertIs(outcome["distance_only"]["level_visited"], False)
        self.assertEqual(summary["different_first_picks"], 1)
        del self.index["INFY", CUTOFF + 2 * STEP]
        outcomes, summary = score_scans([scan], self.index)
        self.assertIsNone(outcomes[0]["indicators"]["level_visited"])
        self.assertEqual(summary["by_method"]["indicators"], {"reviewed": 1, "visited": 0, "unknown": 1})
