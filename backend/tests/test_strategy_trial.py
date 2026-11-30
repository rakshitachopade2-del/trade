"""Synthetic prices exercise strategy boundaries, data availability and missing outcomes."""

import unittest
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

from backend.app.chart_trial import LAG, STEP
from backend.app.relative_moves import large_peer_moves, peer_rankings, qualify_relative
from backend.app.strategy_trial import (FIVE_MINUTE_STOPS, LEVELS, OVERREACTION, blind_scan, evaluate,
                                        fingerprint_for, stock_returns)
from backend.tests.test_chart_trial import CUTOFF, SESSION_OPEN, candle


def setup(symbol, side):
    return {"symbol": symbol, "direction": side, "level": 100, "distance_fraction": 0.04, "distance_bucket": 0,
            "bb_confirmed": True, "rsi_confirmed": True, "rsi": 20 if side == "support" else 80}


def stop():
    return {"as_of": (CUTOFF + LAG).isoformat(), "bar_end": CUTOFF.isoformat(),
            "coverage": {"A": "qualified", "B": "outside_rule", "C": "outside_rule", "D": "outside_rule",
                         "EX": "known_ex_date"},
            "ranked": [setup("A", "support")]}


class StrategyTrialTests(unittest.TestCase):
    def test_threshold_is_inclusive_and_excludes_self(self):
        candidate = setup("A", "resistance")
        returns = {"A": Decimal("1"), "B": 0, "C": 0, "D": 0}
        ranked = qualify_relative([candidate], returns)
        self.assertEqual([item["symbol"] for item in ranked], ["A"])
        self.assertEqual(ranked[0]["relative_move_pp"], 1)
        self.assertEqual(ranked[0]["peer_symbols"], ["B", "C", "D"])
        self.assertEqual(qualify_relative([candidate], {**returns, "A": Decimal("0.99999")}), [])
        self.assertEqual(qualify_relative([candidate], {**returns, "A": -2}), [])
        self.assertEqual(qualify_relative([setup("A", "support")], {**returns, "A": -1})[0]["rank"], 1)
        self.assertNotIn("rank", candidate)

    def test_insufficient_peers_or_subject_never_guesses_relative_move(self):
        cand = setup("A", "support")
        for returns in ({"A": -3, "B": 0, "C": 1}, {"B": 1, "C": 0, "D": 0}):
            levels, relative = peer_rankings([cand], returns)
            self.assertIsNone(levels[0]["relative_move_pp"])
            self.assertEqual(relative, [])
        with self.assertRaises(ValueError):
            qualify_relative([cand], {"A": float("nan")})

    def test_both_outlier_signs_rank_independently_of_chart_setups(self):
        self.assertEqual(large_peer_moves({"A": 8, "B": -8, "C": 0}), [])
        returns = {name: 1 if i % 2 else -1 for i, name in enumerate("HGFEDCBA")}
        rows = large_peer_moves(returns)
        self.assertEqual([r["symbol"] for r in rows], list("ABCDE"))
        self.assertAlmostEqual(rows[0]["excess_pp"], 8 / 7)
        self.assertAlmostEqual(rows[1]["excess_pp"], -8 / 7)
        self.assertEqual(rows[0]["peer_count"], 7)
        self.assertEqual(qualify_relative([], returns), [])

    def test_outlier_above_previous_range_stays_outside_strategy(self):
        scan, index = stop(), {}
        prior = SESSION_OPEN - timedelta(days=3)
        scan["coverage"]["A"] = "outside_rule"
        scan["ranked"] = []
        for i in range(75):
            t = prior + i * STEP
            index["A", t] = candle("A", t, 100, low=99, high=101)
        for symbol in scan["coverage"]:
            for i in range(7):
                t = CUTOFF - (7 - i) * STEP
                index[symbol, t] = candle(symbol, t, 102 if symbol == "A" and i == 6 else 100)
        sessions = [(prior.date(), "regular"), (CUTOFF.date(), "regular")]
        result = blind_scan(scan, index, sessions, [])
        self.assertEqual(result["ranked"][OVERREACTION], [])
        self.assertEqual([row["symbol"] for row in result["outliers"]], ["A"])
        self.assertIn("above the previous", result["outliers"][0]["level_detail"])
        self.assertNotIn("outliers", blind_scan(scan, index, sessions, [], include_outliers=False))

    def test_comparator_excludes_late_and_ineligible_peers(self):
        scan = stop()
        index = {}
        for symbol in scan["coverage"]:
            for i in range(7):
                t = CUTOFF - (7 - i) * STEP
                index[symbol, t] = candle(symbol, t, 99 if i == 6 and symbol == "A" else 100)
        amounts, receipts = stock_returns(scan, index)
        self.assertEqual(amounts, {"A": -1, "B": 0, "C": 0, "D": 0})
        self.assertEqual(receipts["A"], scan["as_of"])
        key = "B", CUTOFF - 6 * STEP
        index[key] = replace(index[key], available_at=CUTOFF + LAG + timedelta(microseconds=1))
        self.assertNotIn("B", stock_returns(scan, index)[0])
        del index["C", CUTOFF - 3 * STEP]
        self.assertNotIn("C", stock_returns(scan, index)[0])

    def test_ranked_charts_and_context_exclude_future_candles(self):
        scan, index = stop(), {}
        for symbol in scan["coverage"]:
            t = SESSION_OPEN
            while t < CUTOFF:
                index[symbol, t] = candle(symbol, t, 98 if symbol == "A" and t == CUTOFF - STEP else 100)
                t += STEP
        sessions = [(CUTOFF.date(), "regular")]
        result = blind_scan(scan, index, sessions, [])
        self.assertEqual(result["ranked"][OVERREACTION][0]["symbol"], "A")
        self.assertEqual(result["charts"]["A"][-1]["bar_end"], CUTOFF.isoformat())
        self.assertNotIn("outcomes", result)
        index["A", CUTOFF] = candle("A", CUTOFF, 1000)
        self.assertEqual(blind_scan(scan, index, sessions, []), result)

    def test_outcome_delay_direction_pairing_and_late_labels(self):
        scan = {**stop(), "ranked": {LEVELS: [setup("A", "support")], OVERREACTION: [setup("B", "resistance")]}}
        index = {}
        for symbol in ("A", "B"):
            for i in range(8):
                start = CUTOFF + i * STEP
                index[symbol, start] = candle(symbol, start, 105 if i == 6 else 100 if i == 1 else 550)
        outcomes, summary, paired = evaluate([scan], index)
        entry = outcomes[0]
        self.assertEqual((entry[LEVELS]["signed_move_pct"], entry[OVERREACTION]["signed_move_pct"]), (5, -5))
        self.assertEqual((paired["paired_signals"], paired["different_first"], paired["paired_scored"]), (1, 1, 1))
        self.assertEqual(summary[LEVELS]["level_visits"], 1)
        key = "B", CUTOFF + 3 * STEP
        index[key] = replace(index[key], available_at=CUTOFF + 8 * STEP)
        _, summary, paired = evaluate([scan], index)
        self.assertIsNone(summary[OVERREACTION]["mean_signed_move_pct"])
        self.assertEqual(summary[OVERREACTION]["unknown"], 1)
        self.assertEqual(paired["paired_scored"], 0)
        self.assertIsNone(paired["mean_signed_move_pct"][LEVELS])

    def test_fingerprints_track_content_and_cohort(self):
        a = {"prices": "100", "members": "200"}
        self.assertEqual(fingerprint_for("october", a), fingerprint_for("october", dict(reversed(a.items()))))
        self.assertNotEqual(fingerprint_for("october", a), fingerprint_for("november", a))
        self.assertNotEqual(fingerprint_for("october", a), fingerprint_for("october", {**a, "prices": "201"}))
        self.assertNotEqual(fingerprint_for("october", a), fingerprint_for("october", a, "hourly"))

    def test_full_cadence_retains_late_unscored_signals_without_doubling_symbol_days(self):
        self.assertEqual(len(FIVE_MINUTE_STOPS), 56)
        self.assertEqual((str(FIVE_MINUTE_STOPS[0]), str(FIVE_MINUTE_STOPS[-1])), ("10:55:00", "15:30:00"))
        scans = []
        for close in FIVE_MINUTE_STOPS[-2:]:
            cutoff = CUTOFF.replace(hour=close.hour, minute=close.minute)
            scans.append({"as_of": (cutoff + LAG).isoformat(), "bar_end": cutoff.isoformat(),
                          "ranked": {LEVELS: [setup("A", "support")], OVERREACTION: []}})
        _, summary, pairs = evaluate(scans, {})
        levels = summary[LEVELS]
        self.assertEqual((levels["signals"], levels["unknown"], levels["distinct_symbol_sessions"]), (2, 2, 1))
        self.assertEqual(pairs["paired_signals"], 0)
