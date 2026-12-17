"""Fictional quote packets exercise the preview without broker access."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from backend.app import live_scanner as live, opening_quotes as quotes, universe_capture as scanner
from backend.app.loader import IST

OPEN = datetime(2026, 12, 16, 9, 15, tzinfo=IST)
TOKENS = {name: i for i, name in enumerate("ABCDE", 1)}
ACTIONS = dict(status="checked", observed_at=OPEN.isoformat(), symbols=["E"], source="Synthetic")
ROSTER = dict(as_of=OPEN.isoformat(), sectors=dict.fromkeys("ABCDE", "Synthetic"), source_sha256="fake")


def packets(at):
    stamp = at.strftime("%Y-%m-%d %H:%M:%S")
    return {"NSE:" + s: dict(timestamp=stamp, last_trade_time=stamp, last_price=102 if s == "A" else 100,
                            ohlc=dict(open=100, close=99), instrument_token=t) for s, t in TOKENS.items()}


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "synthetic.db"

    def test_previous_close_independent_from_intraday_and_known_action_excluded(self):
        result = quotes.preview(packets(OPEN), TOKENS, OPEN, ACTIONS, OPEN, ROSTER)
        self.assertTrue(result["preview"])
        since = result["windows"]["since_open"]
        self.assertEqual((since["compared"], since["total"]), (4, 4))
        self.assertEqual(since["sector_top"][0]["sector_excess_pp"], 2)
        gap = result["windows"]["gap"]
        self.assertIsNone(gap["start"])
        self.assertAlmostEqual(gap["stock_top"][0]["stock_return_pct"], 100 / 99)
        self.assertEqual(result["windows"]["first_15"]["status"], "waiting")
        self.assertIsNone(quotes.preview(packets(OPEN), TOKENS, OPEN, {**ACTIONS, "status": "unknown"}, OPEN, ROSTER))

    def test_late_wrong_or_stale_packets_and_future_roster_cannot_rank(self):
        at = OPEN + timedelta(seconds=50)
        p = packets(at)
        p["NSE:A"]["timestamp"] = (at + timedelta(seconds=1)).isoformat()
        p["NSE:B"]["last_trade_time"] = OPEN.isoformat()
        p["NSE:C"]["instrument_token"] = 1
        p["NSE:D"]["ohlc"]["close"] = None
        data = quotes.preview(p, TOKENS, OPEN, ACTIONS, at, ROSTER)["windows"]
        self.assertEqual(data["since_open"]["total"], 1)
        self.assertEqual(data["since_open"]["compared"], 0)
        self.assertEqual(data["gap"]["total"], 0)
        self.assertIsNone(quotes.preview(p, TOKENS, OPEN, ACTIONS, at,
                                        {**ROSTER, "as_of": (at + timedelta(seconds=1)).isoformat()}))
        self.assertIsNone(quotes.preview(packets(OPEN), TOKENS, OPEN, ACTIONS, at, ROSTER))

    def test_watched_session_batches_quotes_only_before_first_candle(self):
        t = [OPEN - timedelta(minutes=12)]
        def sleep(seconds):
            t[0] += timedelta(seconds=seconds)
        def snapshot(method, route, **kwargs):
            self.assertEqual(method, "GET")
            self.assertTrue(route.startswith("/quote?i=NSE%3A"))
            self.assertEqual(route.count("i="), 5)
            self.assertTrue(OPEN <= t[0] < OPEN + live.INTERVAL)
            return packets(t[0])
        def stop(*args, **kwargs):
            self.assertEqual(t[0], OPEN + live.INTERVAL)
            raise KeyboardInterrupt
        with (patch.object(scanner, "DATABASE", self.path), patch.object(scanner, "now", side_effect=lambda: t[0]),
              patch.object(scanner.time, "sleep", side_effect=sleep),
              patch.object(scanner, "load_watchlist", return_value=TOKENS),
              patch.object(scanner, "ensure_sector_roster", return_value=True),
              patch.object(scanner, "previous_session", return_value=(None, None)),
              patch.object(scanner, "action_symbols", return_value=ACTIONS),
              patch.object(quotes, "request_data", side_effect=snapshot) as read,
              patch.object(scanner, "run_round", side_effect=stop), self.assertRaises(KeyboardInterrupt)):
            scanner.collect_session(True, False, t[0], OPEN + live.INTERVAL, auth="synthetic-secret")
        self.assertEqual(read.call_count, 10)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM workspace_scans").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT count(*) FROM scan_candle_versions").fetchone()[0], 0)
        self.assertNotIn("synthetic-secret", json.dumps(quotes.read(self.path, t[0])))
        self.assertTrue(quotes.read(self.path, t[0])["preview"])
        self.assertIsNone(quotes.read(self.path, OPEN - timedelta(seconds=1)))
        self.assertIsNone(quotes.read(self.path, OPEN + timedelta(minutes=9)))

    def test_failure_waits_for_candles_without_retries(self):
        t = [OPEN]
        def sleep(seconds):
            t[0] += timedelta(seconds=seconds)
        with patch.object(quotes, "request_data", side_effect=quotes.CheckError("Synthetic offline")) as request:
            quotes.capture(self.path, "synthetic", TOKENS, OPEN, ACTIONS, OPEN + live.INTERVAL,
                           clock=lambda: t[0], sleep=sleep, phase=None)
        request.assert_called_once()
        self.assertEqual(t[0], OPEN + live.INTERVAL)
        self.assertFalse(self.path.exists())
