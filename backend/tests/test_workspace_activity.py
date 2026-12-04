"""Temporary, synthetic status markers and publications. No collector/network access."""

import json
import multiprocessing
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from backend.app import catalyst_sources, exchange_brief, paper_trial, universe_capture, workspace_activity as activity
from backend.app.kite_capture_data import collector_lock
from backend.app.live_scanner import RULE
from backend.app.loader import IST


START = datetime(2026, 12, 1, 10, 0, tzinfo=IST)


def exit_during_scan(path):
    with activity.worker_activity(path, "charts", lambda: START) as report:
        report("running", "Reading candles.")
        os._exit(0)


class WorkspaceActivityTests(unittest.TestCase):
    def setUp(self):
        self.temp = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(self.temp) / "synthetic.sqlite"

    def charts(self, at=START):
        return activity.job_status(self.path, "charts", at)

    def test_read_on_empty_installation_and_legacy_collector_lock(self):
        empty = self.charts()
        self.assertEqual(empty["state"], "unknown")
        self.assertIsNone(empty["last_published_at"])
        self.assertEqual(list(self.path.parent.iterdir()), [])
        with collector_lock(self.path):
            legacy = self.charts()
            self.assertEqual(legacy["state"], "unknown")
            self.assertIn("Market-data collector active", legacy["message"])
            self.assertIsNone(legacy["started_at"])
        self.assertEqual(self.charts(), empty)

    def test_snapshot_and_worker_are_independent(self):
        at = START + timedelta(minutes=4)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE workspace_scans(as_of TEXT PRIMARY KEY, bar_end TEXT, payload TEXT)")
            db.execute("INSERT INTO workspace_scans VALUES(?,?,?)",
                       (START.isoformat(), START.isoformat(), json.dumps({"state": "partial"})))
        with activity.worker_activity(self.path, "charts", lambda: at) as report:
            report("running", "Checking charts.")
            running = self.charts(at)
            self.assertEqual((running["state"], running["last_published_at"]), ("running", START.isoformat()))
            expected = at + timedelta(seconds=30)
            report("between", "Next round scheduled.", expected)
            visible = self.charts(at)
            self.assertEqual((visible["state"], visible["next_at"]), ("partial", expected.isoformat()))
        self.assertIsNone(self.charts(at)["next_at"])
        self.assertEqual(self.charts(START + timedelta(minutes=5))["state"], "stale")

    def test_failed_and_concurrent_workers_are_distinct(self):
        with activity.worker_activity(self.path, "earnings", lambda: START) as original:
            original("running", "Checking notices.")
            with self.assertRaises(RuntimeError):
                with activity.worker_activity(self.path, "earnings", lambda: START + timedelta(seconds=1)) as second:
                    second("running", "Later request.")
                    self.assertEqual(activity.job_status(self.path, "earnings", START)["message"], "Checking notices.")
                    raise RuntimeError("Private exception text")
            seen = activity.job_status(self.path, "earnings", START + timedelta(seconds=2))
            self.assertEqual(seen["state"], "running")
        failed = activity.job_status(self.path, "earnings", START + timedelta(seconds=2))
        self.assertEqual(failed["state"], "error")
        self.assertNotIn("Private exception text", str(failed))
        self.assertEqual(activity.job_status(self.path, "earnings", START + timedelta(days=1))["state"], "unknown")

    def test_last_publication_matches_accepted_continuous_session_and_rule(self):
        close = START.replace(hour=15, minute=15)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE workspace_scans(as_of TEXT PRIMARY KEY, bar_end TEXT, payload TEXT)")
            for bar, receipt, rule in ((close, 1, RULE), (close, 2, "old"), (close + timedelta(minutes=5), 6, "old")):
                db.execute("INSERT INTO workspace_scans VALUES(?,?,?)", (
                    (close + timedelta(minutes=receipt)).isoformat(), bar.isoformat(),
                    json.dumps({"state": "current", "rule_version": rule})))
        result = self.charts(close + timedelta(hours=1))
        self.assertEqual(result["last_published_at"], (close + timedelta(minutes=1)).isoformat())

    def test_hard_exit_releases_activity_lease(self):
        process = multiprocessing.get_context("spawn").Process(target=exit_during_scan, args=(self.path,))
        process.start()
        process.join(8)
        if process.is_alive():
            process.kill()
            process.join()
            self.fail("Synthetic collector did not exit")
        self.assertEqual(process.exitcode, 0)
        self.assertEqual(self.charts()["state"], "interrupted")
        with activity.worker_activity(self.path, "charts", lambda: START) as report:
            report("waiting", "Waiting for sign-in.")
            self.assertEqual(self.charts()["state"], "waiting")
        self.assertEqual(self.charts()["state"], "unknown")

    def test_earnings_fallback_reads_only_available_publications(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE runs(as_of TEXT PRIMARY KEY, data TEXT)")
            db.execute("INSERT INTO runs VALUES(?,?)", (START.isoformat(), json.dumps({
                "window_start": START.date().isoformat(), "status": "ready"})))
        self.assertEqual(activity.job_status(self.path, "earnings", START - timedelta(seconds=1))["state"], "unknown")
        self.assertEqual(activity.job_status(self.path, "earnings", START)["state"], "complete")
        with (patch.object(exchange_brief, "database", return_value=self.path),
              patch.object(activity, "DATABASE", self.path), patch.object(paper_trial, "LEDGER", self.path)):
            self.assertEqual(set(activity.workspace_activity()["jobs"]), {"earnings", "charts", "news", "paper", "ideas"})

    def test_normal_collector_entry_points_report_before_external_work(self):
        def begin_brief(*_):
            self.assertEqual(activity.job_status(self.path, "earnings", START)["state"], "running")
            return "synthetic"
        with patch.object(exchange_brief, "_collect_started", side_effect=begin_brief):
            self.assertEqual(exchange_brief.collect(self.path, lambda: START), "synthetic")
        def stop_at_login():
            self.assertEqual(self.charts()["state"], "waiting")
            self.assertIsNone(self.charts()["next_at"])
            raise KeyboardInterrupt
        with (patch.object(universe_capture, "DATABASE", self.path), patch.object(universe_capture, "now", return_value=START),
              patch.object(universe_capture, "interactive_authorization", side_effect=stop_at_login)):
            with self.assertRaises(KeyboardInterrupt):
                universe_capture.run_universe(watch=True)
        self.assertEqual(self.charts()["state"], "interrupted")

    def test_status_file_permission_failures_leave_research_work_available(self):
        with (patch.object(Path, "glob", side_effect=PermissionError),
              patch.object(Path, "unlink", side_effect=PermissionError),
              patch.object(activity.os, "replace", side_effect=PermissionError),
              self.assertLogs(activity.LOG, "WARNING")):
            with activity.worker_activity(self.path, "charts", lambda: START) as report:
                report("running", "Reading candles.")
                self.path.write_bytes(b"research succeeded")
        self.assertEqual(self.path.read_bytes(), b"research succeeded")

    def test_news_coverage_and_paper_cutoff_have_independent_clocks(self):
        stamp = catalyst_sources.stamp(START)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript(catalyst_sources.SCHEMA)
            db.execute("CREATE TABLE protocols(version TEXT PRIMARY KEY, as_of TEXT)")
            db.execute("INSERT INTO protocols VALUES(?,?)", (paper_trial.VERSION, stamp))
            feed = catalyst_sources.FEEDS[0]
            row = dict(catalyst_sources.check(feed), status="ok", checked_at=stamp)
            db.execute("INSERT INTO catalyst_checks VALUES(?, ?, ?)", (feed.key, stamp, json.dumps(row)))
        before = START - timedelta(seconds=1)
        for job in ("news", "paper"):
            self.assertEqual(activity.research_status(self.path, job, before)["state"], "unknown")
        news = activity.research_status(self.path, "news", START)
        self.assertEqual((news["state"], news["source_as_of"]), ("partial", stamp))
        self.assertEqual(activity.research_status(self.path, "paper", START)["state"], "complete")
        self.assertEqual(activity.research_status(self.path, "paper", START + timedelta(days=1))["state"], "stale")
        self.assertIsNone(news["last_published_at"])


if __name__ == "__main__":
    unittest.main()
