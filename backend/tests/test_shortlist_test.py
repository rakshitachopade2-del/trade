"""Synthetic regressions for the frozen same-time shortlist evaluation."""

import json
import unittest
from dataclasses import replace
from datetime import timedelta
from fractions import Fraction

from backend.app.chart_trial import LAG, STEP, rank_scan
from backend.app.models import Eligibility
from backend.app.shortlist_test import (FIVE_MINUTE_STOPS, LEVELS, OVERREACTION, PRIMARY_STOPS, blind_digest,
                                        cadence, compare_order, compare_pool, evaluate_shortlist, freeze_scan,
                                        freeze_shortlist, nearest_target, stock_outcomes, summarize_primary,
                                        summarize_ranking)
from backend.tests.test_chart_trial import PRIOR_OPEN, SESSION_OPEN, SOURCE, candle


class ShortlistTestTests(unittest.TestCase):
    def setUp(self):
        self.symbols = ("A", "B", "C", "D", "EX")
        self.members = [Eligibility(s, "eligible", PRIOR_OPEN, None, PRIOR_OPEN, SOURCE) for s in self.symbols[:-1]]
        self.index = {}
        self.sessions = [(PRIOR_OPEN.date(), "regular"), (SESSION_OPEN.date(), "regular")]
        for s in self.symbols:
            for i in range(75):
                prior, current = PRIOR_OPEN + i * STEP, SESSION_OPEN + i * STEP
                self.index[s, prior] = candle(s, prior, 110, low=100, high=120)
                # A approaches support in the first scan, while D is outside the prior range.
                close = 101 if s == "A" and i == 19 else 110 if s != "D" else 130
                self.index[s, current] = candle(s, current, close)
        self.cutoff = SESSION_OPEN + 20 * STEP

    def base_scan(self, cutoff):
        return rank_scan(self.index, self.members, [], PRIOR_OPEN.date(), cutoff, self.symbols)

    def full_grid(self):
        return {"scans": [self.base_scan(SESSION_OPEN.replace(hour=t.hour, minute=t.minute)) for t in FIVE_MINUTE_STOPS]}

    def test_complete_schedule_and_public_output(self):
        blind = self.full_grid()
        result = evaluate_shortlist(blind, self.index, self.sessions)
        self.assertEqual([(t.hour, t.minute) for t in PRIMARY_STOPS], [(10, 55), (11, 25), (11, 55), (12, 25),
                         (12, 55), (13, 25), (13, 55), (14, 25), (14, 55)])
        frozen = freeze_shortlist(blind, self.index, self.sessions)
        self.assertEqual(result["blind_sha256"], blind_digest(frozen))
        self.assertEqual(result["coverage"]["scannable_chart_observations"], 56 * 4)
        self.assertEqual(result["coverage"]["by_symbol"]["EX"], {"eligibility_unknown": 56})
        self.assertEqual(result["primary"][LEVELS]["scans"], 9)
        self.assertEqual(result["primary"][OVERREACTION]["paired_scans"], 1)
        self.assertEqual(result["days"][str(SESSION_OPEN.date())]["cadence"][LEVELS], result["cadence"][LEVELS])
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        for subset in (blind["scans"][:-1], blind["scans"] + blind["scans"][-1:]):
            with self.assertRaises(ValueError):
                freeze_shortlist({"scans": subset}, self.index, self.sessions)

    def test_freeze_known_targets_independent_from_future_and_exact_midpoint(self):
        scan = self.base_scan(self.cutoff)
        previous = PRIOR_OPEN.date()
        first = freeze_scan(scan, self.index, previous)
        self.assertEqual(first["picks"][LEVELS], ["A"])
        self.assertEqual(first["targets"]["D"], {"direction": "resistance", "level": 120})
        self.assertEqual(first["targets"]["C"], {"direction": "support", "level": 100})
        self.assertNotIn("EX", first["targets"])
        self.assertEqual(nearest_target(0.1, 0.3, 0.2)["direction"], "support")
        key = "A", self.cutoff + STEP
        self.index[key] = candle("A", key[1], 700)
        self.assertEqual(freeze_scan(scan, self.index, previous), first)
        key = "A", self.cutoff - STEP
        self.index[key] = replace(self.index[key], available_at=self.cutoff + LAG + timedelta(microseconds=1))
        with self.assertRaisesRegex(ValueError, "frozen target"):
            freeze_scan(scan, self.index, previous)

    def test_delayed_outcomes_exclude_reaction_bar_and_publish_late_or_missing_as_unknown(self):
        scan = freeze_scan(self.base_scan(self.cutoff), self.index, PRIOR_OPEN.date())
        for i in range(8):
            start = self.cutoff + i * STEP
            self.index["A", start] = candle("A", start, 120 if i == 6 else 110, low=100 if i in (0, 7) else 109)
        observed = stock_outcomes(scan, self.index)
        self.assertFalse(observed["A"]["visit"])
        self.assertAlmostEqual(observed["A"]["return_pct"], 100 / 11)
        key = "B", self.cutoff + 6 * STEP
        self.index[key] = replace(self.index[key], available_at=self.cutoff + 7 * STEP + LAG + timedelta(microseconds=1))
        del self.index["C", self.cutoff + 3 * STEP]
        observed = stock_outcomes(scan, self.index)
        self.assertEqual(set(observed), {"A", "D"})
        self.assertEqual(compare_pool(scan, LEVELS, observed)["status"], "incomplete_outcomes")
        self.assertEqual(compare_order(scan, observed, 1)["status"], "paired")

    def test_picked_sign_controls_and_empty_pools(self):
        scan = {"targets": {s: {"direction": "resistance" if s == "B" else "support"} for s in "ABCD"},
                "picks": {LEVELS: ["A", "B"], OVERREACTION: ["B"]}}
        outcomes = {s: {"visit": s in "AB", "return_pct": i} for s, i in zip("ABCD", [3, 1, 8, 4])}
        row = compare_pool(scan, LEVELS, outcomes)
        self.assertEqual(row["visit_difference_pp"], 100)
        self.assertEqual((row["selected_signed_move_pct"], row["control_signed_move_pct"]), (1, 0))
        row = compare_pool(scan, OVERREACTION, outcomes)
        self.assertEqual(row["control_signed_move_pct"], -5)
        self.assertEqual(row["signed_move_difference_pp"], 4)
        scan["picks"][LEVELS] = list(scan["targets"])
        self.assertEqual(compare_pool(scan, LEVELS, outcomes)["status"], "no_controls")
        scan["picks"][LEVELS] = []
        self.assertEqual(compare_pool(scan, LEVELS, outcomes)["status"], "abstention")

    def test_equal_day_weight_known_denominators_and_leave_one_day_out(self):
        scan = {"targets": {s: {"direction": "support"} for s in "ABCD"}, "picks": {LEVELS: ["A"]}}
        outcomes = {s: {"visit": s == "A", "return_pct": 0} for s in "ABCD"}
        a = compare_pool(scan, LEVELS, outcomes)
        outcomes["A"]["visit"] = False
        outcomes["B"]["visit"] = True
        b = compare_pool(scan, LEVELS, outcomes)
        scan["picks"][LEVELS] = []
        abstention = compare_pool(scan, LEVELS, {})
        result = summarize_primary({"D1": [a, a, abstention], "D2": [b], "D3": [abstention]})
        self.assertAlmostEqual(result["visit_difference_pp"], 100 / 3)
        self.assertEqual((result["scans"], result["paired_scans"], result["abstentions"],
                          result["distinct_stock_days"], result["contributing_days"]), (5, 3, 2, 2, 2))
        sensitivity = result["sensitivity"]["visit_difference_pp"]
        self.assertEqual((sensitivity["positive_days"], sensitivity["tied_days"], sensitivity["negative_days"]),
                         (1, 0, 1))
        self.assertAlmostEqual(sensitivity["leave_one_out_min"], -100 / 3)
        self.assertEqual(sensitivity["leave_one_out_max"], 100)
        empty = summarize_primary({"D3": [abstention]})
        self.assertIsNone(empty["visit_difference_pp"])
        self.assertIsNone(empty["sensitivity"]["visit_difference_pp"]["leave_one_out_min"])

    def test_ranking_orders_only_compete_when_first_or_sets_differ(self):
        scan = {"picks": {LEVELS: list("ABCDE")}, "distance_order": list("BACDE")}
        outcomes = {s: {"visit": s == "A", "return_pct": 0} for s in "ABCDEF"}
        first = compare_order(scan, outcomes, 1)
        self.assertEqual((first["changed"], first["visit_difference_pp"]), (True, 100))
        unchanged = compare_order(scan, outcomes, 5)
        self.assertEqual((unchanged["changed"], unchanged["visit_difference_pp"]), (False, 0))
        scan["distance_order"] = list("BCDEF")
        changed = compare_order(scan, outcomes, 5)
        self.assertEqual(changed["visit_difference_pp"], Fraction(20))
        del outcomes["F"]
        unknown = compare_order(scan, outcomes, 5)
        result = summarize_ranking({"D1": [changed, unknown, unchanged]})
        self.assertEqual((result["candidate_scans"], result["changed_scans"], result["known_scans"],
                          result["changed_known_scans"]), (3, 2, 2, 1))
        self.assertEqual((result["all"]["visit_difference_pp"], result["changed"]["visit_difference_pp"]), (10, 20))

    def test_cadence_counts_symbols_on_adjacent_scans_only_within_date(self):
        def scan(day, picks, all_qualified):
            return {"as_of": day, "picks": {LEVELS: picks}, "qualifiers": {LEVELS: all_qualified}}
        data = [scan("2025-10-13", ["A"], ["A", "B"]), scan("2025-10-13", ["A"], ["A"]),
                scan("2025-10-13", [], []), scan("2025-10-13", ["A"], ["A"]), scan("2025-10-14", ["A"], ["A"])]
        result = cadence(data, LEVELS)
        self.assertEqual((result["nonempty_scans"], result["chart_appearances"], result["distinct_stock_days"],
                          result["qualifying_stock_days_before_cap"], result["consecutive_repeat_appearances"]),
                         (4, 4, 2, 3, 1))
