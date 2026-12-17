"""Fictional candles, prices, trials and clocks only."""

from contextlib import closing
from datetime import timedelta
import json
import sqlite3
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import live_scanner, paper_trial, strategy_screens as screens, strategy_tests as study
from backend.app.main import app
from backend.tests import test_opening_moves as fixture


def stock(closes, *, warm=True, sector="Test"):
    old = fixture.bars(fixture.PRIOR, 100, [90, 110] + [100] * 73) if warm else []
    return dict(rows=fixture.bars(fixture.OPEN, 100, closes), prior=old, sector=sector,
                receipt=live_scanner.timestamp(fixture.OPEN + len(closes) * live_scanner.INTERVAL))


class ScreenTests(unittest.TestCase):
    def test_early_signals_use_previous_observed_closes_only_when_present(self):
        for price, direction in ((91, "long"), (109, "short")):
            rows = screens.rank_screens({"A": stock([price])})
            self.assertEqual({r["method"] for r in rows},
                             {"levels", "rsi", "bands", "levels_rsi", "levels_bands", "confluence"})
            self.assertEqual({r["direction"] for r in rows}, {direction})
            self.assertEqual({r["prior_closes_used"] for r in rows}, {19})
            self.assertEqual(screens.rank_screens({"A": stock([price], warm=False)}), [])
        self.assertEqual(screens.rank_screens({"A": stock([100] * 20)}), [])
        self.assertIsNone(screens.level_test(stock([100])["prior"], 89, 91))
        self.assertIsNone(screens.level_test(stock([100])["prior"], 91, 90))

    def test_opposite_screen_is_identically_ranked_and_self_excluded(self):
        data = {s: stock([101 if s == "A" else 100]) for s in "ABCD"}
        follow, fade = [p for p in screens.rank_screens(data) if p["method"].startswith("sector")]
        self.assertEqual((follow["symbol"], follow["sector_gap_pp"], follow["other_stocks"]), ("A", 1, 3))
        self.assertEqual((follow["direction"], fade["direction"]), ("long", "short"))
        self.assertEqual((follow["rank"], follow["symbol"]), (fade["rank"], fade["symbol"]))
        data["D"]["sector"] = None
        self.assertFalse(any(p["method"].startswith("sector") for p in screens.rank_screens(data)))

    def test_range_must_be_complete_then_broken_and_rank_ties_stable(self):
        for length, expected in ((3, []), (4, list("ABCDE"))):
            data = {k: stock([100, 99, 101, 103][:length]) for k in "FEDCBA"}
            picks = screens.rank_screens(data)
            self.assertEqual([p["symbol"] for p in picks if p["method"] == "range"], expected)
        for minute, period in [(5, "opening"), (15, "opening"), (20, "next"), (45, "next"), (50, "later")]:
            self.assertEqual(screens.period_at(fixture.OPEN + timedelta(minutes=minute)), period)

    def test_costs_and_equal_days_do_not_count_unknowns_or_average_the_daily_sample_twice(self):
        rows = [dict(session="A", gross=1, status="scored")] * 3 + [
            dict(session="B", gross=-2, status="scored"), dict(session="C", gross=None, status="missing")]
        m = study.metric("levels", rows)
        self.assertEqual((m["sessions"], m["scored"], m["net_positive"], m["missing"]), (2, 4, 3, 1))
        for key, expected in dict(mean_net_5bp_pct=0.2, mean_net_10bp_pct=0.15, daily_net_5bp_pct=-0.55,
                                  worst_day_5bp_pct=-2.05, opposite_net_5bp_pct=-0.3).items():
            self.assertAlmostEqual(m[key], expected)

    def test_matched_level_filter_counts_skips_in_denominator_and_charges_only_active(self):
        low = dict(method="levels", period="opening", session="2026-01-05", direction="long", close=90, rsi=30,
                   bands={"lower": 90, "upper": 110})
        high = dict(low, direction="short", rsi=65, close=111)
        skipped = dict(low, rsi=None, bands=None)
        buckets = study.with_filters([dict(period="opening")], [
            (low, 1), (high, -1), (skipped, -0.5), (low, None), (dict(low, method="rsi"), 99)])
        baseline, rsi, bands, both = buckets[0]["level_filters"]
        self.assertEqual([x["active"] for x in (baseline, rsi, bands, both)], [3, 1, 2, 1])
        self.assertEqual(rsi["scored"], 3)
        self.assertAlmostEqual(both["mean_net_5bp_pct"], 0.95 / 3)
        self.assertAlmostEqual(bands["mean_net_10bp_pct"], -0.20 / 3)
        self.assertAlmostEqual(rsi["delta_5bp_pct"], (0.95 + 0.65) / 3)

    def test_random_reference_matches_each_days_kept_count_and_ignores_unknown_outcomes(self):
        # Synthetic gross returns. Day A keeps 2 of 3, day B 1 of 2, day C none.
        base = dict(method="levels", period="next", direction="long", close=90, bands=None)
        rows = [(dict(base, session=day, rsi=rsi), gross) for day, rsi, gross in (
            ("A", 20, 1), ("A", 30, 2), ("A", 50, 6), ("B", 15, -5), ("B", 50, 1),
            ("C", 40, 8), ("C", 20, None))]
        bucket, empty = study.with_filters([dict(period="next"), dict(period="later")], rows)
        self.assertEqual(bucket["selection_rule"], "same-day-random-levels-v1")
        baseline, rsi, bands, both = bucket["level_filters"]
        self.assertEqual((rsi["active"], rsi["scored"]), (3, 6))
        self.assertAlmostEqual(rsi["same_day_random_5bp_pct"], (2 * 3 - 2) / 3 - 0.05)
        self.assertAlmostEqual(baseline["same_day_random_5bp_pct"], baseline["mean_net_5bp_pct"])
        self.assertEqual(bands["mean_net_5bp_pct"], 0)
        for row in (bands, both, *empty["level_filters"]):
            self.assertIsNone(row["same_day_random_5bp_pct"])


class LedgerTests(unittest.TestCase):
    def setUp(self):
        case = fixture.OpeningMovesTests()
        self.addCleanup(case.doCleanups)
        case.setUp()
        case.sectors()
        self.capture = case.capture
        self.cash = case.path
        self.ledger = case.root / "synthetic-paper.sqlite3"
        self.screens = study.path_for(self.ledger)

    def run_at(self, minutes):
        at = fixture.OPEN + timedelta(minutes=minutes)
        with closing(sqlite3.connect(self.cash.resolve().as_uri() + "?mode=ro", uri=True)) as cash:
            cash.row_factory = sqlite3.Row
            study.evaluate_strategies(cash, self.cash, self.ledger, at, lambda: at, lambda: None)
        return study.report(self.screens)

    def test_freeze_before_entry_versus_replay_and_repeated_first_appearance(self):
        first = self.capture(1)
        self.run_at(0)
        self.capture(2)
        report = self.run_at(6)
        self.assertEqual(report["last_scan"], first["as_of"])
        self.assertTrue(report["latest"])
        self.assertFalse(report["cohorts"]["retrospective"][0]["sessions"])
        self.capture(3)
        self.capture(4)
        for _ in range(2):
            report = self.run_at(29)
        with closing(sqlite3.connect(self.screens)) as db:
            rows = db.execute("""SELECT family,scan_as_of,signal FROM paper_signals WHERE symbol='A'
                AND family LIKE '%/sector_follow' ORDER BY scan_as_of""").fetchall()
            self.assertEqual([r[0] for r in rows], ["opening/sector_follow", "next/sector_follow"])
            self.assertEqual(rows[0][1], first["as_of"])
            self.assertEqual(json.loads(rows[0][2])["sector_gap_pp"], 2)
            self.assertEqual(db.execute("SELECT count(*) FROM screen_scans").fetchone()[0], 4)
        self.assertEqual(report["cohorts"]["prospective"][0]["sessions"], 1)
        self.assertEqual(report["cohorts"]["retrospective"][1]["sessions"], 1)
        self.assertFalse(self.ledger.exists())

    def test_missing_coverage_and_corrupt_protocol(self):
        self.capture(checked=False)
        result = self.run_at(50)
        self.assertEqual(result["latest"], [])
        with closing(sqlite3.connect(self.screens)) as db, db:
            db.execute("UPDATE protocols SET sha256='bad'")
        with self.assertRaises(ValueError):
            study.report(self.screens)
        with self.assertRaises(ValueError):
            self.run_at(60)

    def test_registration_after_old_worker_catchup_cannot_backdate_signals(self):
        self.capture(1)
        with closing(sqlite3.connect(self.cash.resolve().as_uri() + "?mode=ro", uri=True)) as cash:
            cash.row_factory = sqlite3.Row
            study.evaluate_strategies(cash, self.cash, self.ledger, fixture.OPEN,
                                      lambda: fixture.OPEN + timedelta(minutes=6), lambda: None)
        report = self.run_at(7)
        self.assertEqual(report["cohorts"]["prospective"][0]["sessions"], 0)
        self.assertEqual(report["cohorts"]["retrospective"][0]["sessions"], 1)

    def test_broken_archive_does_not_hide_live_results_or_run_research_on_read(self):
        with (patch.object(paper_trial, "LEDGER", self.ledger),
              patch("backend.app.screen_archive.summary_for_desk", side_effect=ValueError("unverified"), create=True),
              TestClient(app) as client):
            result = client.get("/api/research/strategy-tests")
        self.assertEqual(result.status_code, 200)
        self.assertIn("archive_error", result.json())
        self.assertFalse(self.screens.exists())
