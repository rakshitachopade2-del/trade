"""Deterministic bookkeeping tests using invented prior and subsequent prices only."""

from dataclasses import replace
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

from backend.app import combined_demo, trend_comparison as study
from backend.app.loader import IST, parse_timestamp

REVIEW = datetime(2026, 12, 16, 9, 31, tzinfo=IST)
DEADLINE = REVIEW.replace(hour=10, minute=10)
TICK = timedelta(microseconds=1)


class TrendComparisonTests(unittest.TestCase):
    def setUp(self):
        self.data = combined_demo.inputs("reject")
        self.name = self.data["symbol"]
        self.daily = study.daily_bars(self.data, "rising")

    def test_daily_history_requires_every_planned_session_and_source(self):
        context = study.trend(self.name, self.daily, REVIEW)
        self.assertEqual(context["observed"], 51)
        self.assertEqual(context["direction"], "up")
        self.assertAlmostEqual(context["ema20"], 99.24)
        self.assertAlmostEqual(context["ema50"], 98.04)
        first = self.daily[0]
        for changes in (dict(symbol="OTHER"), dict(source=""), dict(low=float("nan")), dict(volume=0),
                        dict(bar_end=first.bar_end - TICK), dict(available_at=first.bar_end - TICK),
                        dict(available_at=REVIEW + TICK)):
            bars = (replace(first, **changes), *self.daily[1:])
            self.assertIsNone(study.trend(self.name, bars, REVIEW)["direction"])
        gap = (self.daily[0], *self.daily[:-1])
        self.assertIsNone(study.trend(self.name, gap, REVIEW)["direction"])
        with self.assertRaises(ValueError):
            study.trend(self.name, self.daily, REVIEW.replace(tzinfo=None))

    def test_future_and_revised_daily_prices_cannot_change_the_first_known_values(self):
        original = study.trend(self.name, self.daily, REVIEW)
        changed = replace(self.daily[-1], high=10000, close=10000)
        for receipt in (REVIEW + TICK, REVIEW, changed.available_at + TICK):
            bars = (replace(changed, available_at=receipt), *reversed(self.daily))
            self.assertEqual(study.trend(self.name, bars, REVIEW), original)
        conflict = study.trend(self.name, (changed, *self.daily), REVIEW)
        self.assertIsNone(conflict["direction"])

    def test_same_chart_can_be_a_pullback_or_turn_against_trend(self):
        with patch.object(combined_demo, "later_bars", side_effect=AssertionError("Outcome accessed early")):
            up = study.freeze("bounce", "rising")
            down = study.freeze("bounce", "falling")
            flat = study.freeze("bounce", "flat")
        self.assertEqual(up["opening_pct"], down["opening_pct"])
        self.assertEqual(up["interpretation"], "Possible pullback ending")
        self.assertEqual(down["interpretation"], "Turn against the prior trend")
        self.assertEqual(flat["interpretation"], "Mixed prior trend")
        self.assertEqual([r["sides"]["combined"] for r in (up, down, flat)], [1, 1, 1])
        self.assertEqual([r["sides"]["combined_with_trend"] for r in (up, down, flat)], [1, 0, 0])
        self.assertEqual(study.freeze("decline", "falling")["sides"]["combined_with_trend"], -1)

    def test_missing_coverage_and_deliberate_wait_have_different_cost_treatment(self):
        extra = combined_demo.later_bars(self.name, self.data["decision"])
        waited = study.score(study.freeze("filing", "rising"), extra, as_of=DEADLINE)
        missing = study.score(study.freeze("partial", "rising"), extra, as_of=DEADLINE)
        self.assertEqual(waited["net"]["combined"], {"at_5bp_pct": 0, "at_10bp_pct": 0})
        self.assertIsNone(missing["net"]["combined"])
        self.assertIsNone(missing["net"]["combined_with_trend"])
        self.assertIsNotNone(missing["net"]["opening_reversal"])
        self.assertEqual(study.freeze("new", "rising")["daily"]["observed"], 8)
        self.assertEqual(study.freeze("missing", "rising")["daily"]["observed"], 50)

    def test_identical_delayed_window_and_costs_for_active_methods(self):
        plan = study.freeze("reject", "falling")
        extra = combined_demo.later_bars(self.name, self.data["decision"])
        result = study.score(plan, extra, as_of=DEADLINE)
        self.assertEqual(parse_timestamp(result["start"]), REVIEW.replace(minute=35))
        self.assertEqual(parse_timestamp(result["end"]), DEADLINE.replace(minute=5))
        gross = 100 * (extra[6].close / extra[1].open - 1)
        self.assertAlmostEqual(result["underlying_pct"], gross)
        for key, sign in plan["sides"].items():
            self.assertAlmostEqual(result["net"][key]["at_5bp_pct"], gross * sign - 0.05)
            self.assertAlmostEqual(result["net"][key]["at_10bp_pct"], gross * sign - 0.10)
        revised = replace(extra[6], high=1000, close=1000, available_at=DEADLINE + TICK)
        self.assertEqual(study.score(plan, (revised, *reversed(extra[1:7])), as_of=DEADLINE), result)

    def test_pending_and_late_outcomes_are_never_scored_as_zero(self):
        plan = study.freeze("reject", "rising")
        extra = combined_demo.later_bars(self.name, self.data["decision"])
        before = study.score(plan, extra, as_of=extra[6].available_at - TICK)
        self.assertEqual(before["status"], "pending")
        self.assertIsNone(before["underlying_pct"])
        for changes in (dict(available_at=DEADLINE + TICK), dict(volume=0), dict(source="OTHER")):
            path = (*extra[:6], replace(extra[6], **changes))
            result = study.score(plan, path, as_of=DEADLINE + timedelta(days=1))
            self.assertEqual(result["status"], "missing")
            self.assertTrue(all(x is None for x in result["net"].values()))
        with self.assertRaises(ValueError):
            study.score(plan, extra, as_of=REVIEW - TICK)

    def test_same_eligible_cases_for_all_methods_without_exposure_bias(self):
        report = study.comparison()
        json.dumps(report, allow_nan=False)
        self.assertEqual((report["cases"], report["matched"], report["unmeasured"]), (33, 24, 0))
        for item in report["methods"].values():
            self.assertEqual(item["active"] + item["abstained"], report["matched"])
        original = report["methods"]["combined"]
        aligned = report["methods"]["combined_with_trend"]
        self.assertEqual((original["active"], aligned["active"]), (12, 4))
        for cost in ("5", "10"):
            # The matched backgrounds deliberately reuse outcomes. Retaining one in three
            # should affect the mean with waits and leave the active-only mean unchanged.
            self.assertAlmostEqual(original["mean_net_pct"][cost], aligned["mean_net_pct"][cost] * 3)
            self.assertAlmostEqual(original["active_mean_net_pct"][cost], aligned["active_mean_net_pct"][cost])
