"""Synthetic session display and transport checks, without a broker connection."""

from datetime import datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.app import live_scanner as live, opening_quotes, reanalysis, session_scanner as session
from backend.app import universe_capture as job, workspace_activity as activity
from backend.app.main import app
from backend.tests.test_opening_quotes import ACTIONS, OPEN, ROSTER, TOKENS, packets
from backend.tests.test_session_moves import example


class SessionScannerTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory(dir="/tmp"))) / "demo.sqlite"
        self.socket = self.path.with_suffix(".session.sock")
        self.display = session.Display()

    def test_scanner_owns_volatile_view_and_leaves_no_price_file(self):
        first = OPEN + live.INTERVAL
        clock = [first - timedelta(seconds=35)]
        def advance(seconds):
            clock[0] += timedelta(seconds=seconds)
        with (patch.object(job, "DATABASE", self.path), patch.object(job, "now", side_effect=lambda: clock[0]),
              patch.object(job.time, "sleep", side_effect=advance), patch.object(job, "load_watchlist", return_value=TOKENS),
              patch.object(job, "ensure_sector_roster", return_value=True),
              patch.object(job, "previous_session", return_value=(None, None)),
              patch.object(job, "action_symbols", return_value=ACTIONS),
              patch.object(job, "save_membership", side_effect=AssertionError("No saved membership")),
              patch.object(opening_quotes, "request_data", return_value=packets(clock[0])),
              patch.object(job, "run_round", side_effect=KeyboardInterrupt) as run,
              self.assertRaises(KeyboardInterrupt)):
            job.collect_session(True, False, clock[0], first, auth="fictional-auth",
                                publish=self.display.publish, preview=self.display.preview)
        self.assertEqual(run.call_args.kwargs["publish"], self.display.publish)
        self.assertNotIn(b"fictional-auth", self.display.body)
        self.assertTrue(json.loads(self.display.body)["preview"]["preview"])
        self.assertFalse(self.path.exists())

    def test_round_reuses_limited_collection_without_persisting_predictions(self):
        fake = Mock(denied=False)
        clock = OPEN + live.INTERVAL + timedelta(seconds=1)
        fake.candles.return_value = ([[OPEN.isoformat(), 100, 101, 99, 100, 1]], clock)
        with (patch.object(job, "now", return_value=clock),
              patch.object(job, "save_scan", side_effect=AssertionError("No saved scan"))):
            scan, _ = job.run_round(fake, TOKENS, None, {}, OPEN, ACTIONS, self.path, publish=self.display.publish)
        self.assertEqual(scan["opening"]["windows"]["since_open"]["total"], 4)
        self.assertEqual(fake.candles.call_count, len(TOKENS))
        self.assertFalse(self.path.exists())

    def test_session_appears_only_on_live_reads_and_vanishes_on_exit(self):
        scan, parts = example()
        observed = datetime.fromisoformat(scan["as_of"])
        # The synthetic clock controls the request. No previous saved or live prices are read.
        with (patch.object(live, "DATABASE", self.path), patch.object(live, "datetime") as clock,
              patch("backend.app.kite_capture_data.DATABASE", self.path),
              patch("backend.app.workspace_catalysts.review_scan", side_effect=lambda s, **kw: s),
              patch("backend.app.opening_news.annotate", side_effect=lambda o, **kw: o),
              patch.object(session.sector_data, "roster_at", return_value=parts["roster"]),
              patch.object(live, "read_brief", return_value={"status": "not_run"}),
              TestClient(app) as client):
            clock.now.return_value = observed
            with session.broadcast(self.display, self.socket):
                self.assertEqual(self.socket.stat().st_mode & 0o077, 0)
                self.assertTrue(live.charts()["session_only"])
                self.assertIsNone(live.charts()["as_of"])
                self.display.publish(
                    self.path, datetime.fromisoformat(scan["bar_end"]), observed,
                    datetime.fromisoformat(scan["previous_session"]).date(),
                    datetime.fromisoformat(scan["universe_observed_at"]), scan["coverage"], [], {},
                    parts["receipts"], scan["corporate_actions"], input_batches=parts["batches"],
                    previous_evidence=scan["previous_session_evidence"], market_context=None, prior_levels={},
                    reference_batches=parts["priors"])
                status = activity.job_status(self.path, "charts", observed)
                self.assertEqual(status["last_published_at"], scan["as_of"])
                self.assertTrue(status["session_only"])
                response = client.get("/api/workspace/relative-moves")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                data = response.json()
                self.assertTrue(data["session_only"])
                self.assertEqual(data["opening"]["windows"]["first_15"]["total"], 5)
                self.assertEqual(data["sector_outliers"][0]["symbol"], "A")
                self.assertIsNone(live.charts(as_of=scan["as_of"])["as_of"])
                with self.assertRaises(HTTPException) as error:
                    reanalysis.source_scan(self.path, observed)
                self.assertEqual(error.exception.status_code, 409)
            self.assertIsNone(session.current(self.socket))
            self.assertFalse(self.path.exists())
            self.assertFalse(self.socket.exists())
            self.assertIsNone(live.charts()["as_of"])

    def test_old_quote_expires_without_replacing_a_candle(self):
        opening = opening_quotes.preview(packets(OPEN), TOKENS, OPEN, ACTIONS, OPEN, ROSTER)
        self.display.preview(opening)
        with (session.broadcast(self.display, self.socket), patch.object(live, "DATABASE", self.path),
              patch("backend.app.kite_capture_data.DATABASE", self.path), patch.object(live, "datetime") as clock):
            clock.now.return_value = OPEN
            self.assertTrue(live.relative_moves()["opening"]["preview"])
            clock.now.return_value = OPEN + opening_quotes.MAX_AGE + timedelta(seconds=1)
            self.assertNotIn("preview", live.relative_moves()["opening"])

    def test_fallback_cannot_remove_a_non_socket(self):
        self.socket.write_bytes(b"existing file")
        self.assertIsNone(session.current(self.socket))
        with self.assertRaises(OSError), session.broadcast(self.display, self.socket):
            self.fail("Unexpected listener")
        self.assertEqual(self.socket.read_bytes(), b"existing file")
