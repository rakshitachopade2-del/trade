"""Synthetic RSS snapshots in an isolated SQLite file. No real company records."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from backend.app import catalyst_sources as feeds
from backend.app.opening_news_audit import audit


DAY = "2026-12-16"


def stamp(clock):
    return feeds.stamp(f"{DAY}T{clock}+05:30")


class OpeningNewsAuditTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "synthetic.sqlite3"
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript(feeds.SCHEMA)

    def write(self, sql, *values):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(sql, values)

    def roster(self, clock="09:10", contract="2026-12-15"):
        data = dict(observed_at=stamp(clock), eligible=["DEMO_A"], contract_date=contract)
        self.write("INSERT INTO catalyst_rosters VALUES (?,?,?)", DAY, stamp(clock), json.dumps(data))

    def checks(self, clock="09:30", **updates):
        for feed in feeds.FEEDS:
            row = dict(feeds.check(feed), status="ok", checked_at=stamp(clock),
                       oldest_published_at="2026-12-12T09:15:00+05:30", latest_published_at=stamp("09:16"))
            row.update(updates)
            self.write("INSERT INTO catalyst_checks VALUES (?,?,?)", feed.key, stamp(clock), json.dumps(row))

    def item(self, key, seen, published="09:16", symbol="DEMO_A"):
        item = dict(id=key, symbol=symbol, source=feeds.FEEDS[0].key, scope="company", title="Synthetic news",
                    first_seen_at=stamp(seen), published_at=stamp(published), content_hash=key + seen)
        self.write("INSERT INTO catalyst_items VALUES (?,?,?,?,?,?)", key, stamp(seen), stamp(published), symbol,
                   item["content_hash"], json.dumps(item))

    def report(self, cutoff="10:00"):
        return audit(stamp(cutoff), path=self.path)

    def test_exclusive_end_inclusive_receipts_and_no_publisher_data_in_output(self):
        self.roster()
        self.checks()
        self.item("AT_OPEN", "09:31", "09:15")
        self.item("PRE", "09:29", "09:14:59")
        self.item("AT_END", "09:31", "09:30")
        self.item("OTHER", "09:31", symbol="DEMO_B")
        self.item("LAST", "09:50", "09:29:59.999999")
        self.item("FUTURE", "09:50:00.000001")
        original = self.path.read_bytes()
        report = self.report()
        total = report["totals"]
        self.assertEqual((total["initial_items"], total["review_items"], total["late_first_seen"]), (1, 2, 1))
        self.assertEqual(report["days"][0]["initial"]["status"], "partial")
        for value in ("DEMO_A", "Synthetic news", "AT_OPEN"):
            self.assertNotIn(value, json.dumps(report))
        self.assertEqual(original, self.path.read_bytes())

    def test_distinguishes_corrections_from_newly_seen_ids(self):
        self.roster()
        self.checks()
        self.item("CHANGED", "09:20")
        self.item("CHANGED", "09:43")
        self.item("REMOVED", "09:22")
        self.item("REMOVED", "09:44", symbol=None)
        self.item("REASSIGNED", "09:23", symbol="DEMO_B")
        self.item("REASSIGNED", "09:42")
        self.item("NEW", "09:41")
        self.assertEqual(self.report()["days"][0]["changes"],
                         dict(changed_in_place=1, no_longer_matched=1, revised_into_window=1, late_first_seen=1))

    def test_late_roster_cannot_backfill_initial_match_or_generate_paired_total(self):
        self.roster("09:32")
        self.checks("09:40")
        self.item("LATE", "09:40")
        self.assertFalse(self.report("09:31")["days"])
        report = self.report()
        day = report["days"][0]
        self.assertEqual(day["initial"]["status"], "missing_roster")
        self.assertIsNone(day["initial"]["matched_items"])
        self.assertEqual(day["review"]["matched_items"], 1)
        self.assertIsNone(day["changes"])
        self.assertNotIn("initial_items", report["totals"])

    def test_future_contract_file_is_unusable(self):
        self.roster(contract="2026-12-17")
        self.checks()
        self.assertEqual(self.report()["days"][0]["review"]["status"], "missing_roster")

    def test_absent_checks_are_unknown_and_unfinished_review_stays_pending(self):
        self.roster()
        self.assertFalse(self.report("09:30:59")["days"])
        day = self.report("09:31")["days"][0]
        self.assertEqual(day["initial"]["status"], "missing_checks")
        self.assertIsNone(day["initial"]["matched_items"])
        self.assertIsNone(day["review"])
        self.checks("09:39")
        self.assertEqual(self.report()["days"][0]["initial"], day["initial"])
        self.assertEqual(self.report()["days"][0]["review"]["matched_items"], 0)

    def test_continuous_history_required_and_malformed_clock_cannot_prove_coverage(self):
        self.roster()
        since = "2026-12-13T09:15:00+05:30"
        self.checks("09:29", covered_from=since)
        self.assertFalse(self.report()["days"][0]["initial"]["both_kinds_checked_through_close"])
        self.checks("09:31", covered_from=since)
        self.assertEqual(self.report()["totals"]["complete_initial"], 1)
        self.checks("09:40", covered_from=since, latest_published_at=stamp("09:41"))
        self.assertEqual(self.report()["days"][0]["review"]["status"], "missing_checks")
        self.checks("09:42", covered_from=since, oldest_published_at=stamp("09:39"))
        self.assertEqual(self.report()["days"][0]["review"]["status"], "missing_checks")

    def test_naive_time_rejected_and_missing_database_never_created(self):
        with self.assertRaises(ValueError):
            audit(DAY + "T09:31", path=self.path)
        missing = self.path.with_name("missing.sqlite3")
        with self.assertRaises(sqlite3.OperationalError):
            audit(stamp("10:00"), path=missing)
        self.assertFalse(missing.exists())
