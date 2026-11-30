"""Synthetic fixtures exercise storage, lineage, read-only access and safe replay."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from backend.app import earnings_reaction_store as store


class ReactionStoreTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "private" / "brief.sqlite3"
        self.filings = {"events": [
            {"symbol": s, "period_end": q, "released_at": None, "reason": "synthetic_missing"}
            for s in store.SYMBOLS for q in store.PERIODS]}
        self.market = {
            "prices": [], "actions": [], "eligibility": [], "sources": [{"source_id": "fixture"}],
            "sessions": [{"date": "2024-04-05", "kind": "regular", "source_id": "fixture"}],
            "action_coverage": [{"symbol": s, "from": "2024-04-05", "to": "2024-04-30",
                                 "source_id": "fixture"} for s in store.SYMBOLS]}

    def test_reads_before_first_run_do_not_create_database(self):
        self.assertIsNone(store.load_study(self.path))
        self.assertFalse(self.path.exists())

    def test_reuse_immutable_study_and_corrected_filing(self):
        first, reused = store.save_study(self.filings, self.market, self.path)
        self.assertFalse(reused)
        with patch.object(store, "score", side_effect=AssertionError("cached input rescored")):
            self.assertEqual((first, True), store.save_study(self.filings, self.market, self.path))
        report = store.load_study(self.path)
        self.assertEqual(report["id"], first)
        self.assertEqual(len(report["events"]), 24)
        self.assertEqual(report["by_symbol"]["INFY"]["unscored"], 8)
        self.filings["events"][0]["reason"] = "synthetic_missing_revision"
        second, reused = store.save_study(self.filings, self.market, self.path)
        self.assertFalse(reused)
        self.assertNotEqual(first, second)
        self.assertEqual(store.load_study(self.path)["id"], second)
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute("SELECT count(*) FROM reaction_inputs").fetchone()[0], 3)
            self.assertEqual(db.execute("SELECT count(*) FROM reaction_outcomes").fetchone()[0], 48)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_failure_preserves_brief_and_preceding_study(self):
        first, _ = store.save_study(self.filings, self.market, self.path)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO notices VALUES(?,?)", ("synthetic", json.dumps({"test": 1})))
        self.market["action_coverage"] = []
        with self.assertRaisesRegex(ValueError, "corporate-action"):
            store.save_study(self.filings, self.market, self.path)
        self.assertEqual(store.load_study(self.path)["id"], first)
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute("SELECT count(*) FROM reaction_inputs").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT count(*) FROM notices").fetchone()[0], 1)

    def test_excluded_filing_keeps_its_slot_without_using_unverified_values(self):
        excluded = self.filings["events"].pop()
        self.filings["excluded"] = [dict(symbol=excluded["symbol"], period_end=excluded["period_end"],
                                        filing_id="fixture", reason="Changed source awaiting review")]
        self.market["eligibility"].append(dict(symbol=excluded["symbol"], period_end=excluded["period_end"],
                                               event_date=None, eligible=False, source_id=None, reason="missing_release_time"))
        store.save_study(self.filings, self.market, self.path)
        events = store.load_study(self.path)["events"]
        self.assertEqual(len(events), 24)
        actual = next(e for e in events if e.get("filing_id") == "fixture")
        self.assertEqual(actual["reason"], "Changed source awaiting review")
        self.assertIsNone(actual["released_at"])

    def test_period_linkage_and_dates_of_eligibility(self):
        event = self.filings["events"][0]
        event["released_at"] = "2024-04-10T14:12:00+05:30"
        row = dict(symbol=event["symbol"], period_end=event["period_end"], event_date="2024-04-10",
                   eligible=True, expiry="2024-04-25", witness_session="2024-04-09",
                   available_at="2024-04-11T18:30:00+05:30", source_id="fixture")
        self.market["eligibility"].append(row)
        result = store.score(self.filings, self.market, store.AS_OF)
        self.assertEqual(result["events"][0]["reason"], "dated_eligibility_not_verified")
        row["event_date"] = "2024-04-11"
        with self.assertRaisesRegex(ValueError, "release date changed"):
            store.score(self.filings, self.market, store.AS_OF)

    def test_financial_facts_remain_queryable_with_their_source(self):
        event = self.filings["events"][0]
        event["released_at"] = "2024-04-10T14:12:00+05:30"
        fact = dict(metric="fixture_profit", scope="fixture_consolidated", unit="fixture_unit", value=10,
                    prior_year_value=None, available_at=event["released_at"], source_sha256="fixture")
        event["fundamentals"] = [fact]
        store.save_study(self.filings, self.market, self.path)
        with closing(sqlite3.connect(self.path)) as db, db:
            value, prior, data = db.execute("SELECT value, prior_year_value, data FROM reaction_financials").fetchone()
        self.assertEqual(value, 10)
        self.assertIsNone(prior)
        self.assertEqual(json.loads(data)["source_sha256"], "fixture")

    def test_profit_change_counts_scored_days_and_requires_filed_comparative(self):
        date = "2024-04-10T14:12:00+05:30"
        fact = dict(metric=store.PROFIT_METRIC, scope="Consolidated", unit="INR crore", period_end="2024-03-31",
                    prior_year_period_end="2023-03-31", value=101, prior_year_value=100, available_at=date)
        event = dict(symbol="INFY", period_end=fact["period_end"], released_at=date, fundamentals=[fact],
                     days=[{"day": 1, "stock_pct": -2}])
        missing = dict(event, fundamentals=[dict(fact, available_at="2024-04-11T12:00:00+05:30")])
        changed_scope = dict(event, fundamentals=[dict(fact, comparison_caution="Synthetic scope change")])
        groups = store.reported_profit_groups([event, dict(event, days=[]), missing, changed_scope])["INFY"]
        self.assertEqual(groups["higher"], {"quarters": 2, "measured": 1, "up": 0, "down": 1,
                                            "flat": 0, "median_stock_pct": -2})
        self.assertEqual(groups["unknown"]["quarters"], 1)
        self.assertEqual(groups["not_comparable"]["quarters"], 1)
