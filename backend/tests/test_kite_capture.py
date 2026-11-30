"""End-to-end collector tests with fictional prices and a temporary database."""

import io
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from backend.app import kite_capture as capture
from backend.app.kite_check import CheckError
from backend.app.loader import IST


OPEN = datetime(2026, 11, 30, 9, 15, tzinfo=IST)


def fictional_rows(count):
    return [[(OPEN + i * capture.INTERVAL).isoformat(), 10, 11, 9, 10, 100]
            for i in range(count)]


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / "private-data" / "pilot.sqlite"
        self.enterContext(patch.object(capture, "DATABASE", self.database))
        self.session_login = self.enterContext(patch.object(capture, "interactive_authorization",
                                                           return_value="mock-session"))
        self.instruments = self.enterContext(patch.object(capture, "load_watchlist", return_value={"INFY": 12345}))
        self.http = self.enterContext(patch.object(capture, "request_data"))
        self.sleep = self.enterContext(patch.object(capture.time, "sleep"))
        self.clock = self.enterContext(patch.object(capture, "now", return_value=OPEN + capture.INTERVAL))
        self.output = self.enterContext(redirect_stdout(io.StringIO()))

    def test_pre_open_and_weekends_do_not_login(self):
        for moment in [OPEN, OPEN - timedelta(days=1), OPEN - timedelta(days=2)]:
            self.clock.return_value = moment
            self.assertEqual(capture.collect(watch=True), 0)
        self.session_login.assert_not_called()
        self.assertFalse(self.database.exists())

    def test_full_path_records_receipt_time_separately_from_bar_close(self):
        request_time = OPEN + capture.INTERVAL + timedelta(seconds=4)
        received = request_time + timedelta(seconds=2)
        self.clock.side_effect = [request_time] * 6 + [received]
        self.http.return_value = {"candles": fictional_rows(2)}  # Includes a still-forming bar.
        self.assertEqual(capture.collect(), 0)
        method, target = self.http.call_args.args
        url = urlsplit(target)
        self.assertEqual((method, url.path), ("GET", "/instruments/historical/12345/5minute"))
        self.assertEqual(parse_qs(url.query), {"from": ["2026-11-30 09:15:00"], "to": ["2026-11-30 09:19:59"]})
        self.assertEqual(self.http.call_args.kwargs, {"authorization": "mock-session"})
        with closing(sqlite3.connect(self.database)) as db:
            rows = db.execute("SELECT symbol, bar_end, available_at FROM candle_observations").fetchall()
        self.assertEqual(len(rows), 1)
        symbol, end, available = rows[0]
        self.assertEqual((symbol, datetime.fromisoformat(end), datetime.fromisoformat(available)),
                         ("INFY", OPEN + capture.INTERVAL, received))
        self.assertIn("INFY 1/1", self.output.getvalue())
        self.assertIn("Excluded", self.output.getvalue())

    def test_at_and_after_1530_do_not_login_or_fetch(self):
        for moment in (OPEN.replace(hour=15, minute=30), OPEN.replace(hour=19)):
            self.clock.return_value = moment
            for watch in (True, False):
                self.assertEqual(capture.collect(watch=watch), 0)
        self.session_login.assert_not_called()
        self.http.assert_not_called()
        self.sleep.assert_not_called()

    def test_pilot_login_completed_at_deadline_stops_before_instrument_lookup(self):
        self.clock.side_effect = [OPEN.replace(hour=15, minute=29), OPEN.replace(hour=15, minute=30)]
        self.assertEqual(capture.collect(watch=True), 0)
        self.session_login.assert_called_once()
        self.instruments.assert_not_called()

    def test_watch_catches_up_and_resumes_after_partial_failure(self):
        self.instruments.return_value = {"INFY": 11, "TCS": 22}
        self.clock.return_value = OPEN.replace(hour=15, minute=11)
        self.http.side_effect = [{"candles": fictional_rows(71)}, CheckError("Connection interrupted")]
        with self.assertRaisesRegex(CheckError, "TCS"):
            capture.collect(watch=True)
        # Resume at 15:11 for the last continuous candle at 15:15.
        def after_sleep(seconds):
            if seconds > 1:
                self.clock.return_value = OPEN.replace(hour=15, minute=15, second=10)

        self.sleep.side_effect = after_sleep
        self.http.side_effect = [{"candles": fictional_rows(i)} for i in (71, 71, 72, 72)]
        self.assertEqual(capture.collect(watch=True), 0)
        with closing(sqlite3.connect(self.database)) as db:
            counts = db.execute("SELECT symbol, count(*) FROM candle_observations GROUP BY symbol").fetchall()
        self.assertEqual(counts, [("INFY", 72), ("TCS", 72)])
        self.assertIn("INFY 72/72, TCS 72/72 | new observations 2", self.output.getvalue())

    def test_no_option_matches_skips_price_requests(self):
        self.instruments.return_value = {}
        with self.assertRaisesRegex(CheckError, "No pilot stock"):
            capture.collect()
        self.http.assert_not_called()
