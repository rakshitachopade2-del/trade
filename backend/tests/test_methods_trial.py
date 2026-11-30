"""Synthetic rule, information-clock and return-accounting regressions."""

import json
import unittest
from dataclasses import replace
from datetime import timedelta

from backend.app.chart_trial import LAG, STEP, rank_scan
from backend.app.methods_trial import (HOURLY, LEVELS, MATCHED, OPENING, compare_scan, freeze_methods,
                                      match_controls, opening_signals, score_methods, summarize_comparison,
                                      summarize_methods)
from backend.app.models import Eligibility
from backend.app.shortlist_test import PRIMARY_STOPS, blind_digest
from backend.app.strategy_trial import FIVE_MINUTE_STOPS
from backend.tests.test_chart_trial import PRIOR_OPEN, SESSION_OPEN, SOURCE, candle


class MethodsTrialTests(unittest.TestCase):
    def setUp(self):
        self.symbols = list("ABCDEFGXY")
        self.index = {}
        self.sessions = [(PRIOR_OPEN.date(), "regular"), (SESSION_OPEN.date(), "regular")]
        self.cutoff = SESSION_OPEN + 20 * STEP
        self.members = [Eligibility(s, "eligible", PRIOR_OPEN, None, PRIOR_OPEN, SOURCE) for s in self.symbols]
        for s in self.symbols:
            for i in range(75):
                ref, t = PRIOR_OPEN + i * STEP, SESSION_OPEN + i * STEP
                self.index[s, ref] = candle(s, ref, 110, high=120, low=100)
                self.index[s, t] = candle(s, t, 110, high=111, low=109)
        # A–F all approach support. A–E rank ahead of F on exact distance. A–E have
        # a bearish completed first hour; F's hour is bullish. The forming hour is ignored.
        for j, s in enumerate("ABCDEF"):
            self.put(s, 11, 111 if s == "F" else 109)
            self.put(s, 18, 105)
            self.put(s, 19, 100.2 + j * .1)
        self.put("G", 18, 100.1)
        self.put("G", 19, 100.2)
        for s, prev, last in (("X", 115, 116), ("Y", 105, 104)):
            self.put(s, 18, prev)
            self.put(s, 19, last)

    def put(self, s, i, close):
        start = SESSION_OPEN + i * STEP
        self.index[s, start] = candle(s, start, close)

    def history(self):
        return {"scans": [rank_scan(self.index, self.members, [], PRIOR_OPEN.date(),
                                    SESSION_OPEN.replace(hour=t.hour, minute=t.minute), self.symbols)
                          for t in FIVE_MINUTE_STOPS]}

    def test_replica_sees_only_known_bars_and_hourly_filters_before_cap(self):
        blind = self.history()
        frozen = freeze_methods(blind, self.index, self.sessions)
        self.assertEqual(len(frozen), len(PRIMARY_STOPS))
        scan = frozen[0]
        self.assertNotIn("F", scan["picks"][LEVELS])
        self.assertEqual(scan["picks"][HOURLY], ["F"])
        self.assertEqual(scan["features"]["F"]["hour_end"], (SESSION_OPEN + 12 * STEP).isoformat())
        self.assertEqual(scan["features"]["F"]["hour_open"], 110)
        self.assertEqual(scan["picks"][OPENING][:2], ["A", "B"])
        self.assertEqual(scan["opening_signs"]["A"], -1)
        self.assertEqual(scan["matches"][0], {"pick": "A", "control": "G", "distance_gap": 0})
        self.assertTrue(all(abs(sign) == 1 for _, sign in scan["controls"][OPENING]))
        before = blind_digest([scan])
        self.put("A", 21, 8_000)
        self.assertEqual(blind_digest(freeze_methods(self.history(), self.index, self.sessions)[:1]), before)
        key = "A", self.cutoff - STEP
        self.index[key] = replace(self.index[key], available_at=self.cutoff + LAG + timedelta(seconds=1))
        scan2 = freeze_methods(self.history(), self.index, self.sessions)[0]
        self.assertNotIn("A", scan2["features"])
        self.assertEqual(scan2["coverage"]["A"], "missing_or_late_bars")
        with self.assertRaises(ValueError):
            freeze_methods({"scans": blind["scans"][:-1]}, self.index, self.sessions)

    def test_exact_caliper_greedy_matching_and_breakout_boundaries(self):
        def f(close, prev, side="support", low=100, high=120):
            return {"side": side, "level": low if side == "support" else high,
                    "prior_low": low, "prior_high": high, "close": close, "previous_close": prev}
        features = {"P": f(101, 102), "Q": f(101.8, 102), "B": f(102, 101.5),
                    "A": f(102, 101), "FAR": f(102.00001, 101), "CROSS": f(99.9, 99.8),
                    "OPP": f(119, 119.8, "resistance"), "FLAT": f(100, 100, low=100, high=100)}
        coverage = {s: "qualified" if s in ("P", "Q") else "outside_rule" for s in features}
        out = match_controls(["P", "Q"], features, coverage)
        self.assertEqual([(r["pick"], r["control"]) for r in out], [("P", "A"), ("Q", "B")])
        self.assertEqual(out[0]["distance_gap"], .05)
        for s in ("A", "B"):
            del features[s]
        self.assertEqual(match_controls(["P"], features, coverage), [])
        def opening(low, high, close, prev):
            return {"opening_low": low, "opening_high": high, "close": close, "previous_close": prev}
        picks, signs = opening_signals({"A": opening(99, 101, 102, 101), "B": opening(9, 11, 8, 9),
                                       "high": opening(99, 101, 101, 100), "flat": opening(9, 9, 11, 10),
                                       "wrong": opening(9, 11, 8, 7), "C": opening(98, 99, 100, 99)})
        self.assertEqual((picks, signs), (["C", "A", "B"], {"A": 1, "B": -1, "C": 1}))

    def test_direction_specific_control_rates_and_full_outcomes(self):
        scan = {"as_of": "2026-01-06", "targets": {s: {"direction": "support"} for s in "XYZCT"},
                "picks": {LEVELS: ["X"], OPENING: ["X", "Y", "Z"], MATCHED: ["X"], HOURLY: ["X"]},
                "opening_signs": {"X": 1, "Y": 1, "Z": -1},
                "controls": {OPENING: [["C", 1], ["T", 1], ["C", 1], ["T", 1], ["C", -1], ["T", -1]],
                             MATCHED: [["C", 1]], HOURLY: [["X", 1]]}}
        outcomes = {s: {"return_pct": r, "visit": s in "XY"} for s, r in zip("XYZCT", [2,0,1,6,0])}
        row = compare_scan(scan, OPENING, outcomes)
        self.assertAlmostEqual(float(row["selected"]["gross_pct"]), 1/3)
        self.assertEqual(row["selected"]["wins"], 1)
        self.assertEqual(row["selected"]["flats"], 1)
        self.assertEqual(row["selected"]["losses"], 1)
        # The weighted control basket moves up, but only 2 of 6 pick/peer signed exposures are positive.
        self.assertEqual(row["control"]["gross_pct"], 1)
        self.assertAlmostEqual(float(row["control"]["favorable_pct"]), 100/3)
        self.assertEqual(row["control_count"], 2)
        self.assertIsNone(row["selected"]["revisit_pct"])
        del outcomes["C"]
        row = compare_scan(scan, OPENING, outcomes)
        self.assertEqual((row["status"], row["comparison_status"]), ("scored", "incomplete_outcomes"))
        row = compare_scan(scan, MATCHED, outcomes)
        self.assertEqual(row["status"], "incomplete_outcomes")
        row = compare_scan(scan, HOURLY, outcomes)
        self.assertEqual((row["shared_count"], row["comparison_status"]), (1, "scored"))

    def test_equal_session_weight_nested_denominators_and_costs(self):
        scan = {"as_of": "2026-01-05", "targets": {"A": {"direction": "support"}},
                "picks": {LEVELS: ["A"], HOURLY: ["A"]}, "controls": {HOURLY: [["A", 1]]}}
        win = compare_scan(scan, HOURLY, {"A": {"return_pct": 1, "visit": True}})
        scan["as_of"] = "2026-01-06"
        loss = compare_scan(scan, HOURLY, {"A": {"return_pct": -2, "visit": False}})
        stats = summarize_methods([win, win, loss], HOURLY)
        self.assertEqual((stats["gross_pct"], stats["favorable_pct"], stats["revisit_pct"]), (-.5, 50, 50))
        self.assertEqual((stats["wins"], stats["losses"], stats["scored_charts"]), (2, 1, 3))
        self.assertAlmostEqual(stats["net_pct_by_cost_bps"]["5"], -.55)
        ref = summarize_comparison([win, win, loss], HOURLY)
        self.assertEqual((ref["shared_picks"], ref["gross_difference_pp"]), (3, 0))
        scan["picks"][HOURLY] = []
        skip = compare_scan(scan, HOURLY, {})
        empty = summarize_methods([skip], HOURLY)
        self.assertEqual((empty["gross_pct"], empty["contributing_days"], empty["abstentions"]), (None, 0, 1))

    def test_full_scoring_uses_delayed_bars_and_keeps_frozen_ledger(self):
        frozen = freeze_methods(self.history(), self.index, self.sessions)
        before = blind_digest(frozen)
        for i in range(20, 28):
            self.put("A", i, 90 if i in (20, 27) else 110)
        self.put("A", 26, 111)
        entry = score_methods(frozen, self.index)
        self.assertEqual(entry["blind_sha256"], before)
        self.assertEqual(blind_digest(frozen), before)
        observed = entry["outcomes"][0]["underlyings"]["A"]
        self.assertAlmostEqual(observed["return_pct"], 100/110)
        self.assertFalse(observed["visit"])
        self.assertEqual(json.loads(json.dumps(entry, allow_nan=False)), entry)
        key = "A", self.cutoff + 6 * STEP
        self.index[key] = replace(self.index[key], available_at=self.cutoff + 7 * STEP + LAG + timedelta(seconds=1))
        late = score_methods(frozen, self.index)
        self.assertNotIn("A", late["outcomes"][0]["underlyings"])
        self.assertGreater(late["methods"][LEVELS]["incomplete_outcomes"], 0)
