"""Condition analysis using only fictional benchmark, price and peer observations."""

from dataclasses import replace
from datetime import datetime, time, timedelta
import unittest

from backend.app import condition_examples as cases, condition_study as split, market_conditions as cond
from backend.app import pullback_demo as demo, pullback_evaluation as study
from backend.app.loader import IST
from backend.app.sector_pullback import STEP, freeze, review

DAY = demo.FIRST


def example(name):
    return cond.classify(*split.inputs(name, DAY))


def a0(result):
    return next(s for s in result["stocks"] if s["symbol"] == "DEMO_A0")


class MarketTests(unittest.TestCase):
    def test_direction_and_width_are_distinct(self):
        for case, direction, wide in [
            ("uptrend", "uptrend", False), ("downtrend", "downtrend", False),
            ("sideways", "sideways", False), ("volatile", "choppy", True), ("missing", "unknown", None),
        ]:
            market = example(case)["market"]
            self.assertEqual((market["direction"], market["high_range"]), (direction, wide))
        self.assertEqual(example("volatile")["market"]["move_pct"], 0)
        self.assertEqual(example("volatile")["market"]["range_pct"], 2)
        decision, refs = split.inputs("uptrend", DAY)
        bars = (*refs.bars[:2], replace(refs.bars[2], high=101))
        market = cond.classify(decision, replace(refs, bars=bars))["market"]
        self.assertEqual((market["direction"], market["high_range"]), ("uptrend", True))

    def test_choppy_path_cannot_masquerade_as_smooth_trend(self):
        decision, refs = split.inputs("volatile", DAY)
        last = replace(refs.bars[-1], close=100.6, high=100.6)
        data = cond.classify(decision, replace(refs, bars=(*refs.bars[:-1], last)))
        self.assertEqual(data["market"]["direction"], "mixed")
        self.assertLess(data["market"]["efficiency"], 0.65)

    def test_benchmark_cutoff_revision_order_and_conflicts(self):
        decision, refs = split.inputs("uptrend", DAY)
        stamp = decision.snapshot.as_of
        last = refs.bars[-1]
        changed = replace(last, high=200, close=200)
        late = replace(changed, available_at=stamp + timedelta(microseconds=1))
        revision = replace(changed, available_at=stamp)
        future = replace(last, bar_start=last.bar_end, bar_end=last.bar_end + STEP,
                         available_at=last.bar_end + STEP)
        original = cond.classify(decision, refs)
        for extra in (late, revision, future):
            self.assertEqual(original, cond.classify(decision, replace(refs, bars=(extra, *refs.bars))))
        for incomplete in ((*refs.bars, changed), (*refs.bars[:2], late), refs.bars[1:]):
            market = cond.classify(decision, replace(refs, bars=incomplete))["market"]
            self.assertIsNone(market["move_pct"])
            self.assertEqual(market["path_pct"], [None] * 4)
        with self.assertRaises(ValueError):
            cond.classify(decision, replace(refs, benchmark=replace(refs.benchmark, symbol="DEMO_A1")))
        with self.assertRaises(ValueError):
            cond.classify(replace(decision, confirmed=()), refs)

    def test_overnight_gap_is_independent_of_since_open_and_prior_must_be_known(self):
        fade, filled = a0(example("gap_fade")), a0(example("gap_fill"))
        self.assertEqual((fade["gap_state"], filled["gap_state"]), ("partial_fade", "filled"))
        self.assertAlmostEqual(fade["opening_gap_pct"], 100 * 2 / 98)
        self.assertEqual(fade["move_pct"], -1)
        self.assertEqual(example("gap_fill")["market"]["gap_state"], "filled")
        decision, refs = split.inputs("gap_fade", DAY)
        prior = refs.closes[0]
        for wrong in (replace(prior, end=prior.end - timedelta(days=1)),
                      replace(prior, available_at=decision.snapshot.as_of + STEP),
                      replace(prior, price=0), replace(prior, source="")):
            row = a0(cond.classify(decision, replace(refs, closes=(wrong,))))
            self.assertIsNone(row["opening_gap_pct"])
            self.assertEqual((row["move_pct"], row["gap_state"]), (-1, "unknown"))
        self.assertEqual(a0(cond.classify(decision, replace(refs, closes=(replace(prior, price=102),))))["gap_state"],
                         "extended")

    def test_ex_self_peer_breadth_and_initial_vs_confirmed(self):
        sector = a0(example("sector"))
        self.assertEqual((sector["peer_count"], sector["peers_aligned"], sector["driver"]), (3, 3, "sector"))
        self.assertEqual((sector["peer_move_pct"], sector["initial_gap_pp"], sector["gap_pp"]), (1.1, 1.8, 0.1))
        self.assertEqual(a0(example("uptrend"))["driver"], "market")
        self.assertEqual(a0(example("reversal"))["driver"], "stock_outlier")
        self.assertTrue(a0(example("reversal"))["confirmed"])
        self.assertFalse(a0(example("continuation"))["confirmed"])
        self.assertIsNone(a0(example("missing"))["opening_gap_pct"])
        self.assertEqual(a0(example("missing"))["gap_pp"], 2)

    def test_one_large_peer_is_not_sector_consensus(self):
        decision, refs = split.inputs("sector", DAY)
        latest = decision.snapshot
        stocks = list(latest.stocks)
        for i, close in enumerate((103.3, 100, 100), 1):
            old = stocks[i].bars[2]
            new = replace(old, close=close, low=min(old.open, close), high=max(old.open, close))
            stocks[i] = replace(stocks[i], bars=(*stocks[i].bars[:2], new))
        decision = review(decision.shortlist, replace(latest, stocks=tuple(stocks)))
        row = a0(cond.classify(decision, refs))
        self.assertEqual((row["peer_move_pct"], row["peers_aligned"], row["driver"]), (1.1, 1, "mixed"))

    def test_incomplete_peer_universe_cannot_substitute_a_new_member(self):
        decision, refs = split.inputs("sideways", DAY)
        updated = replace(decision.snapshot, stocks=decision.snapshot.stocks[:3] + decision.snapshot.stocks[4:])
        revised = review(freeze(decision.shortlist.snapshot), updated)
        result = cond.classify(revised, refs)
        self.assertEqual(result["unavailable"], ["DEMO_A3"])
        row = a0(result)
        self.assertIsNone(row["gap_pp"])
        self.assertEqual(row["driver"], "unknown")


class SplitTests(unittest.TestCase):
    def setUp(self):
        self.tag = split.label(*split.inputs("reversal", DAY))
        self.end = datetime.combine(DAY, time(10, 6), IST)

    def report(self, pairs):
        return split.breakdown(demo.SESSIONS, pairs, registered_at=self.end.replace(hour=8),
                               as_of=self.end, calendar_source=cases.SOURCE)

    def test_swapping_future_outcomes_cannot_change_frozen_label_or_reveal_early_performance(self):
        a, b = (study.score_day(self.tag.decision, split._outcomes(self.tag.decision, i), as_of=self.end)
                for i in (0, 3))
        self.assertNotEqual(a.reversals, b.reversals)
        report = self.report([(self.tag, a)])
        self.assertEqual(report, self.report([(self.tag, b)]))
        self.assertNotIn("groups", report)
        with self.assertRaisesRegex(ValueError, "labels"):
            self.report([(replace(self.tag, digest="bad"), a)])
        with self.assertRaisesRegex(ValueError, "labels"):
            self.report([(split.label(*split.inputs("uptrend", DAY)), a)])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.report([(self.tag, a), (self.tag, a)])

    def test_paired_day_weights_and_fixed_slots_match_parent(self):
        score = study.score_day(self.tag.decision, split._outcomes(self.tag.decision, 0), as_of=self.end)
        for bp in (5, 10):
            parent = score.arms(bp)
            total = split._contribution(score, [0, 1], bp)
            self.assertEqual(total["random"], parent["random"])
            self.assertEqual(total["unfiltered"], parent["all"])
            self.assertEqual(total["confirmed"], parent["confirmed"])
            only_skipped = split._contribution(score, [1], bp)
            self.assertEqual(only_skipped["confirmed"], 0)
            self.assertEqual(only_skipped["random"], 0)

    def test_walkthrough_and_synthetic_study_are_explicit_and_session_counts_do_not_inflate(self):
        cases_out = split.walkthrough()
        self.assertEqual({r["id"] for r in cases_out}, set(cases.CASES))
        self.assertTrue(all(r["mode"] == "synthetic" and len(r["stocks"]) == 2 for r in cases_out))
        report = split.synthetic_study()
        self.assertEqual((report["mode"], report["complete"], report["selective"]), ("synthetic", 60, 24))
        for axis in ("direction", "range", "market_gap"):
            self.assertEqual(sum(r["sessions"] for r in report["groups"][axis].values()), 60)
        self.assertEqual(report["groups"]["direction"]["unknown"]["sessions"], 6)
        self.assertEqual(report["groups"]["market_gap"]["filled"]["sessions"], 6)
        self.assertEqual(report["groups"]["stock_pattern"]["sector"]["sessions"], 6)
        self.assertEqual(report["groups"]["stock_gap"]["unknown"]["sessions"], 6)
        self.assertEqual(len(report["labels"]), 60)
