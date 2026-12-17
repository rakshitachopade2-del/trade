"""Synthetic-only blind chart comparison fixtures."""

from datetime import datetime, timedelta
import json
import math
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from backend.app import chart_patterns, live_scanner, review_fixtures as fixture
from backend.app.loader import IST


class ReviewFixtureTests(TestCase):
    def test_committed_file_reproduces_exactly_and_identifies_the_exercise(self):
        path = Path(__file__).resolve().parents[2] / "frontend/src/reviewFixtures.json"
        raw = path.read_text(encoding="utf-8")
        self.assertEqual(raw, fixture.render())
        data = json.loads(raw)
        self.assertEqual(data, fixture.exercise())
        self.assertEqual(data["mode"], "synthetic")
        self.assertTrue(data["source"].startswith("SYNTHETIC"))
        self.assertEqual(data["version"], "blind-chart-review-v1")
        self.assertEqual(data["rule"], live_scanner.RULE)

    def test_every_close_has_arrived_before_the_same_review(self):
        data = fixture.exercise()
        cutoff = datetime.fromisoformat(data["as_of"])
        self.assertEqual(cutoff, datetime(2026, 10, 30, 10, 56, tzinfo=IST))
        ends = list(map(datetime.fromisoformat, data["ends"]))
        receipts = list(map(datetime.fromisoformat, data["available_at"]))
        self.assertEqual(ends, [cutoff.replace(hour=9, minute=20) + timedelta(minutes=5*i) for i in range(20)])
        for end, seen in zip(ends, receipts, strict=True):
            self.assertLessEqual(end, seen)
            self.assertLessEqual(seen, cutoff)

    def test_missing_early_and_late_receipts_cannot_enter_the_ranking(self):
        for receipts in (fixture.RECEIPTS[:-1],
                         (fixture.OPEN,) + fixture.RECEIPTS[1:],
                         fixture.RECEIPTS[:-1] + (fixture.AS_OF + timedelta(seconds=1),)):
            with patch.object(fixture, "RECEIPTS", receipts), self.assertRaises(ValueError):
                fixture.exercise()

    def test_both_methods_rank_the_same_eligible_names_with_no_repeated_pools(self):
        rounds = fixture.exercise()["rounds"]
        self.assertEqual(len(rounds), 4)
        names, paths = set(), set()
        for pool in rounds:
            ranked = []
            self.assertEqual(len(pool["charts"]), 8)
            for chart in pool["charts"]:
                symbol, closes = chart["symbol"], chart["closes"]
                self.assertRegex(symbol, r"^DEMO_\d{2}$")
                self.assertNotIn(symbol, names)
                self.assertNotIn(tuple(closes), paths)
                names.add(symbol)
                paths.add(tuple(closes))
                self.assertEqual(len(closes), 20)
                self.assertTrue(all(math.isfinite(p) and p > 0 for p in closes))
                setup = chart_patterns.chart_setup(chart["high"], chart["low"], closes)
                self.assertIsNotNone(setup)
                self.assertEqual(chart["direction"], setup["direction"])
                self.assertEqual(chart["level"], setup["level"])
                ranked.append(dict(setup, symbol=symbol))
            distance = sorted(ranked, key=lambda r: (r["distance_fraction"], r["symbol"]))
            desk = sorted(ranked, key=chart_patterns.chart_priority)
            self.assertEqual(pool["desk"], [r["symbol"] for r in desk[:5]])
            self.assertEqual(pool["distance"], [r["symbol"] for r in distance[:5]])
            self.assertEqual(len(set(pool["desk"]) & set(pool["distance"])), 3)
            for ranking in (desk, distance):
                self.assertIn(sum(row["direction"] == "support" for row in ranking[:5]), (2, 3))
