"""Exercise the automatic workers at the daily boundary with a fictional session clock."""

import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from threading import Event
from unittest.mock import patch

from backend.app import catalyst_watch, live_session_recheck, paper_trial, workspace_activity
from backend.app.loader import IST


CLOSE = datetime(2026, 12, 8, 15, 30, tzinfo=IST)


class WorkerCutoffTests(unittest.TestCase):
    def test_news_reports_work_and_next_check_while_the_worker_holds_its_lock(self):
        at = CLOSE - timedelta(minutes=2)
        stop = Event()
        with tempfile.TemporaryDirectory() as temp:
            store = Path(temp) / "news.sqlite"
            directory = workspace_activity.marker_dir(store, "news")
            def marker():
                record, live = workspace_activity.read_marker(next(directory.glob("*.json")))
                self.assertTrue(live)
                return record
            def capture(*args, **kwargs):
                self.assertEqual(marker()["state"], "running")
                return []
            def wait(seconds):
                self.assertEqual(seconds, 45)
                self.assertEqual(marker()["state"], "between")
                self.assertEqual(marker()["next_at"], (at + timedelta(seconds=45)).isoformat())
                return True
            with (
                patch.object(catalyst_watch, "database", return_value=store),
                patch.object(catalyst_watch, "datetime", wraps=datetime) as clock,
                patch.object(catalyst_watch.catalyst_sources, "capture", side_effect=capture),
                patch.object(catalyst_watch, "save_new_reviews", return_value=""),
                patch.object(stop, "wait", side_effect=wait),
            ):
                clock.now.return_value = at
                catalyst_watch.watch(stop)
            self.assertEqual(list(directory.glob("*.json")), [])

    def test_paper_reports_failed_work_then_times_its_retry(self):
        at = CLOSE - timedelta(minutes=2)
        stop = Event()
        with tempfile.TemporaryDirectory() as temp:
            store = Path(temp) / "paper.sqlite"
            directory = workspace_activity.marker_dir(store, "paper")
            states = []
            def wait(seconds):
                record, live = workspace_activity.read_marker(next(directory.glob("*.json")))
                self.assertTrue(live)
                self.assertEqual(seconds, 20)
                self.assertEqual(record["next_at"], (at + timedelta(seconds=20)).isoformat())
                states.append(record["state"])
                return len(states) == 2
            with (
                patch.object(paper_trial, "LEDGER", store),
                patch.object(paper_trial, "clock", return_value=at),
                patch.object(paper_trial, "run_once", side_effect=[ValueError("test fixture"), None]),
                patch.object(stop, "wait", side_effect=wait),
                self.assertLogs(paper_trial.LOG, level="ERROR"),
            ):
                paper_trial.watch(stop)
            self.assertEqual(states, ["error", "between"])
            self.assertEqual(list(directory.glob("*.json")), [])

    def test_catalyst_capture_can_start_only_the_first_of_two_requests(self):
        at = CLOSE - timedelta(seconds=1)

        def first_response(url):
            nonlocal at
            at = CLOSE
            return b"fixture"

        def capture(path, *, fetch):
            fetch("first")
            fetch("second")
            self.fail("The source batch continued at the cutoff")

        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(catalyst_watch, "database", return_value=Path(temp) / "news.sqlite"),
            patch.object(catalyst_watch, "datetime", wraps=datetime) as clock,
            patch.object(catalyst_watch.catalyst_sources, "capture", side_effect=capture),
            patch.object(catalyst_watch.catalyst_sources, "fetch_public", side_effect=first_response) as network,
            patch.object(catalyst_watch, "save_new_reviews") as review,
        ):
            clock.now.side_effect = lambda tz: at
            catalyst_watch.watch(Event())
            network.assert_called_once_with("first")
            review.assert_not_called()

    def test_paper_watcher_limits_last_wait_and_skips_the_next_pass(self):
        at = CLOSE - timedelta(seconds=1)
        stop = Event()

        def wait(seconds):
            nonlocal at
            self.assertEqual(seconds, 1)
            at = CLOSE
            return False

        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(paper_trial, "LEDGER", Path(temp) / "paper.sqlite"),
            patch.object(paper_trial, "clock", side_effect=lambda: at),
            patch.object(paper_trial, "run_once") as score,
            patch.object(stop, "wait", side_effect=wait) as pause,
        ):
            paper_trial.watch(stop)
            paper_trial.watch(stop)
            score.assert_called_once()
            pause.assert_called_once_with(1)

    def test_recheck_at_cutoff_does_not_start_another_round(self):
        with (
            patch.object(live_session_recheck, "datetime", wraps=datetime) as clock,
            patch.object(live_session_recheck, "recheck") as review,
        ):
            clock.now.return_value = CLOSE
            live_session_recheck.run_session(CLOSE.date(), CLOSE.time(), True)
            review.assert_not_called()
