"""Synthetic checks of the blind time window, fixed controls and 60-session gate."""

from dataclasses import replace
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
import json
import unittest

from backend.app import pullback_demo as demo, pullback_evaluation as study, sector_pullback as rule
from backend.app.loader import IST


def at(day, hour, minute):
    return datetime.combine(day, time(hour, minute), IST)


FIRST = demo.FIRST
START = at(FIRST, 9, 35)
END = at(FIRST, 10, 5)
CUTOFF = END + rule.STEP
LAST = at(demo.SESSIONS[-1], 10, 10)
REGISTERED = at(FIRST, 9, 14)


def report(days, as_of=LAST, sessions=demo.SESSIONS, registered=REGISTERED):
    return study.assess(sessions, days, as_of=as_of, registered_at=registered, calendar_source=demo.SOURCE)


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.review = demo._decision(FIRST)
        self.bars = tuple(demo._outcomes(FIRST, -1))

    def score(self, bars, at_time=CUTOFF):
        return study.score_day(self.review, bars, as_of=at_time)

    def test_fixed_window_and_controls_on_opposite_sides(self):
        # Fictional A rose and turned. B fell and kept falling, so B is skipped.
        def snapshot(count):
            snap = demo._snapshot(FIRST, count)
            leader = snap.stocks[4]
            falling = tuple(demo._bar(b.symbol, b.bar_start, 200 - b.open, 200 - b.close) for b in leader.bars)
            return replace(snap, stocks=(*snap.stocks[:4], replace(leader, bars=falling), *snap.stocks[5:]))
        boundary = replace(snapshot(3), as_of=at(FIRST, 9, 34))
        self.review = rule.review(rule.freeze(snapshot(2)), boundary)
        with self.assertRaises(ValueError):
            rule.review(self.review.shortlist, replace(boundary, as_of=boundary.as_of + timedelta(microseconds=1)))
        bars = [demo._bar(symbol, START + i * rule.STEP, 100, 99 if i == 5 else 100)
                for symbol in ("DEMO_A0", "DEMO_B0") for i in range(6)]
        earlier = demo._bar("DEMO_A0", START - rule.STEP, 2000, 100)
        future = demo._bar("DEMO_A0", END, 99, 1)
        scored = self.score([earlier, *bars, future])
        self.assertEqual(scored, self.score(bars))
        self.assertEqual(scored.reversals, (1, -1))
        self.assertEqual(scored.arms(10), dict(confirmed=0.18, all=-0.04, random=-0.02, cash=0.0,
                                               direction_matched=0.18, continuation=-0.22))
        self.assertAlmostEqual(scored.arms(5)["confirmed"], 0.19)
        with self.assertRaises(ValueError):
            scored.arms(0)

    def test_future_receipts_and_missing_skipped_stock_cannot_improve_a_day(self):
        early = self.score(self.bars, END)
        self.assertEqual(early.status, "pending")
        self.assertIsNone(early.arms(10))
        middle = self.bars[8]
        for bad in (None, replace(middle, volume=0),
                    replace(middle, available_at=CUTOFF + timedelta(microseconds=1))):
            bars = self.bars[:8] + self.bars[9:] + ((bad,) if bad else ())
            score = self.score(bars, CUTOFF + rule.STEP)
            self.assertEqual((score.status, score.missing, score.reversals), ("missing", ("DEMO_B0",), ()))
            self.assertIsNone(score.arms(10))
        self.assertEqual(self.score(self.bars, CUTOFF.astimezone(timezone.utc)), self.score(self.bars))
        self.assertEqual(self.score([*self.bars[:-1], replace(self.bars[-1], available_at=CUTOFF)]).status,
                         "complete")

    def test_revisions_are_order_independent_and_same_first_receipt_conflicts_fail(self):
        first = self.bars[0]
        revision = replace(first, open=2, low=2, available_at=first.available_at + timedelta(seconds=3))
        other = replace(revision, open=3)
        expected = self.score(self.bars)
        self.assertEqual(expected, self.score([revision, other, *reversed(self.bars)]))
        self.assertEqual(expected, self.score([*self.bars, other, revision]))
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            self.score([*self.bars, replace(revision, available_at=first.available_at)])

    def test_reject_altered_review_and_malformed_evidence(self):
        for changed in (replace(self.review, confirmed=()), replace(self.review, gaps_pp=()),
                        replace(self.review, shortlist=replace(self.review.shortlist, version="other"))):
            with self.assertRaises(ValueError):
                study.score_day(changed, self.bars, as_of=CUTOFF)
        b = self.bars[0]
        for changed in (replace(b, source="other"), replace(b, high=float("nan")),
                        replace(b, bar_end=b.bar_end - timedelta(seconds=1)),
                        replace(b, available_at=b.bar_start), replace(b, volume=-1)):
            with self.assertRaises(ValueError):
                self.score([changed, *self.bars[1:]])
        for bad in (START - rule.STEP, CUTOFF.replace(tzinfo=None)):
            with self.assertRaises(ValueError):
                self.score(self.bars, bad)

    def test_verified_no_candidates_is_flat(self):
        def flat(count):
            s = demo._snapshot(FIRST, count)
            stocks = tuple(replace(r, bars=tuple(demo._bar(b.symbol, b.bar_start, 100, 100)
                                                 for b in r.bars)) for r in s.stocks)
            return replace(s, stocks=stocks)
        self.review = rule.review(rule.freeze(flat(2)), flat(3))
        self.assertEqual(set(self.score([]).arms(10).values()), {0.0})

    def test_no_comparable_sector_is_unavailable_even_without_any_picks(self):
        def sparse(count):
            snap = demo._snapshot(FIRST, count)
            return replace(snap, stocks=snap.stocks[:3])
        self.review = rule.review(rule.freeze(sparse(2)), sparse(3))
        result = self.score([])
        self.assertIsNone(result.arms(10))
        summary = report([result], CUTOFF)
        self.assertEqual(summary["complete"], 0)
        self.assertEqual(summary["unavailable"][0]["reason"], "no_peer_coverage")

    def test_no_confirmations_still_require_control_outcomes(self):
        a, b = demo._snapshot(FIRST, 2), demo._snapshot(FIRST, 3)
        self.review = rule.review(rule.freeze(replace(a, stocks=a.stocks[4:])), replace(b, stocks=b.stocks[4:]))
        self.assertFalse(self.review.confirmed)
        self.assertEqual(self.score([]).status, "missing")
        arms = self.score(self.bars).arms(10)
        self.assertEqual((arms["confirmed"], arms["random"], arms["all"]), (0.0, 0.0, -0.02))


class GateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.good, cls.flat = [], []
        for day in demo.SESSIONS:
            stamp = at(day, 10, 6)
            decision = demo._decision(day)
            cls.good.append(study.score_day(decision, demo._outcomes(day, -1), as_of=stamp))
            # Only the first sector is present. Its only pick always confirms.
            first = demo._snapshot(day, 2)
            third = demo._snapshot(day, 3)
            one = rule.review(rule.freeze(replace(first, stocks=first.stocks[:4])),
                              replace(third, stocks=third.stocks[:4]))
            cls.flat.append(study.score_day(one, demo._outcomes(day, -1), as_of=stamp))

    def test_blind_until_the_last_session_and_unavailable_stays_separate(self):
        before = self.good[-2].as_of
        early = report(self.good, before)
        self.assertEqual(early, report(self.good[:-1], before))
        self.assertEqual((early["status"], early["complete"]), ("in_progress", 59))
        self.assertNotIn("primary_10bp", early)
        pending = study.score_day(self.good[-1].decision, [], as_of=self.good[-1].as_of)
        self.assertEqual(report([*self.good[:-1], pending], pending.as_of)["status"], "in_progress")
        done = report([*self.good[:-1], pending])
        self.assertEqual(done["unavailable"][0]["reason"], "incomplete")
        self.assertEqual(len(done["daily"]), 59)
        self.assertAlmostEqual(done["primary_10bp"]["mean_pct"]["confirmed"], 0.18)

    def test_declared_coverage_and_selectivity_thresholds(self):
        self.assertEqual(report(self.good[:53])["reasons"], ["coverage"])
        enough = report(self.good[:54])
        self.assertEqual((enough["complete"], len(enough["unavailable"])), (54, 6))
        self.assertEqual(enough["status"], "replication_required")
        self.assertEqual(report(self.good[:19] + self.flat[19:])["reasons"], ["selection"])
        enough = report(self.good[:20] + self.flat[20:])
        self.assertEqual(enough["selective"], 20)
        self.assertIn("uncertainty", enough)
        self.assertEqual(enough["uncertainty"]["weeks"], 12)

    def test_invalid_plan_duplicates_and_altered_scores_fail_closed(self):
        a = self.good[0]
        for days in ([a, a], [replace(a, reversals=(Decimal("100"), Decimal("0")))],
                     [replace(a, version="other")]):
            with self.assertRaises(ValueError):
                report(days)
        for dates in (demo.SESSIONS[:-1], demo.SESSIONS[::-1], (FIRST,) * 60):
            with self.assertRaises(ValueError):
                report([], sessions=dates)
        with self.assertRaises(ValueError):
            report([], registered=at(FIRST, 9, 15))

    def test_positive_but_uncertain_weeks_remain_inconclusive(self):
        # Seven favorable weeks and five adverse ones. Five bp cannot rescue uncertainty.
        moves = (-1,) * 35 + (1,) * 25
        a = demo.run(moves)
        self.assertEqual(a["status"], "inconclusive")
        self.assertIn("cash:uncertain", a["reasons"])
        self.assertGreater(a["primary_10bp"]["paired"]["cash"]["without_best_pp"], 0)
        self.assertLess(a["uncertainty"]["paired_95pct_pp"]["cash"][0], 0)
        self.assertEqual(json.dumps(a, allow_nan=False), json.dumps(demo.run(moves), allow_nan=False))

    def test_stronger_day_is_removed_separately_for_each_comparison(self):
        # Synthetic daily controls with deliberately different peak differences.
        rows = self.good[:3]
        class Example:
            def __init__(self, day, actual, all_names):
                self.session = day.session
                self.values = dict(cash=0, confirmed=actual, all=all_names, random=0,
                                   continuation=-actual, direction_matched=0)

            def arms(self, cost):
                return self.values
        stats, _ = study._summarize([Example(rows[0], 4, 4), Example(rows[1], 2, -5), Example(rows[2], 1, 2)], 10)
        self.assertEqual(stats["paired"]["cash"]["without_best_pp"], 1.5)
        self.assertEqual(stats["paired"]["all"]["without_best_pp"], -0.5)
