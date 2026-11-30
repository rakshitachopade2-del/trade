"""Fictional prices for the fixed-window scorer."""

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.app.kite_capture_data import INTERVAL, SOURCE
from backend.app.live_scanner import open_store
from backend.app.loader import IST
from backend.app.paper_outcomes import HOLD, entry_at, score_signal


PUBLISHED = datetime(2026, 11, 30, 10, 2, 17, tzinfo=IST)
START = PUBLISHED.replace(minute=5, second=0)
END = START + HOLD
SOURCE_ID = SOURCE.format(instrument_token=78)


class PaperOutcomesTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = open_store(Path(directory.name) / "candles.sqlite")
        self.addCleanup(self.db.close)
        self.signal = {"session": PUBLISHED.date().isoformat(), "scan_as_of": PUBLISHED.isoformat(),
                       "symbol": "SYNTH", "instrument_token": 78, "signal_direction": "long"}

    def bar(self, step, *, stamp=None, ended=None, seen=None, opening=100, closing=102, high=120,
            volume=20, symbol="SYNTH", token=78, source=SOURCE_ID):
        stamp = stamp or START + step * INTERVAL
        ended = ended or stamp + INTERVAL
        seen = seen or ended + timedelta(seconds=5)
        self.db.execute("INSERT INTO scan_candle_versions VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (symbol, token, stamp.isoformat(), ended.isoformat(), opening, high, 80, closing,
                         volume, seen.isoformat(), source))

    def test_manual_review_delay_and_exact_exchange_boundary(self):
        boundary = START - timedelta(minutes=1)
        self.assertEqual(entry_at(boundary.astimezone(timezone.utc)), START)
        self.assertEqual(entry_at(boundary + timedelta(microseconds=1)), START + INTERVAL)
        self.assertEqual(entry_at(PUBLISHED.isoformat()), START)
        with self.assertRaises(ValueError):
            entry_at(PUBLISHED.replace(tzinfo=None))

    def test_uses_entry_open_and_exit_close_and_retains_first_versions(self):
        for i in range(6):
            self.bar(i)
        self.bar(0, opening=110, seen=END + timedelta(minutes=1))
        self.bar(5, closing=90, seen=END + timedelta(minutes=1))
        for direction, signed in (("long", 2.0), ("short", -2.0)):
            result = score_signal(self.db, {**self.signal, "signal_direction": direction}, END + INTERVAL)
            self.assertEqual((result["status"], result["gross_pct"], result["stock_return_pct"]), ("scored", signed, 2.0))
            self.assertEqual((result["entry_price"], result["exit_price"]), (100, 102))
            self.assertEqual(result["exit_at"], END.isoformat())
            self.assertEqual(result["available_at"], (END + timedelta(seconds=5)).isoformat())
            self.assertEqual(len(result["candle_receipts"]), 6)

    def test_late_middle_bar_cannot_be_used_before_its_receipt(self):
        delayed = END + timedelta(seconds=7, microseconds=40)
        for i in range(6):
            self.bar(i, seen=delayed if i == 1 else None)
        self.assertEqual(score_signal(self.db, self.signal, END - timedelta(seconds=1))["status"], "pending")
        missing = score_signal(self.db, self.signal, delayed - timedelta(microseconds=1))
        self.assertEqual((missing["status"], missing["observed_bar_count"]), ("missing", 5))
        self.assertNotIn("gross_pct", missing)
        ready = score_signal(self.db, self.signal, delayed)
        self.assertEqual(ready["available_at"], delayed.isoformat())
        self.assertLess(ready["exit_received_at"], ready["available_at"])

    def test_wrong_identity_stale_misaligned_and_impossible_prices_cannot_complete_window(self):
        for step in (0, 1, 2, 3, 5):
            self.bar(step)
        at = START + 4 * INTERVAL
        self.bar(4, symbol="OTHER")
        self.bar(4, token=77)
        self.bar(4, source="Synthetic unrelated feed", seen=at + INTERVAL)
        self.bar(4, stamp=at + timedelta(seconds=1))
        self.bar(4, ended=at + timedelta(minutes=9), seen=END + timedelta(seconds=1))
        self.bar(4, seen=at + INTERVAL - timedelta(microseconds=1))
        self.bar(4, opening=121, seen=at + INTERVAL + timedelta(seconds=1))
        self.bar(4, stamp=at - timedelta(days=3))
        self.assertEqual(score_signal(self.db, self.signal, END + INTERVAL)["observed_bar_count"], 5)
        self.bar(4, seen=at + INTERVAL + timedelta(seconds=2))
        self.assertEqual(score_signal(self.db, self.signal, END + INTERVAL)["status"], "scored")

    def test_zero_volume_entry_and_exit_and_late_session(self):
        for zero in (0, 5):
            self.db.execute("DELETE FROM scan_candle_versions")
            for i in range(6):
                self.bar(i, volume=0 if zero == i else 10)
            self.assertEqual(score_signal(self.db, self.signal, END + INTERVAL)["status"], "missing")
        last_window = PUBLISHED.replace(hour=14, minute=44, second=0)
        signal = {**self.signal, "scan_as_of": last_window.isoformat()}
        self.assertEqual(score_signal(self.db, signal, last_window)["status"], "pending")
        late = last_window + timedelta(microseconds=1)
        signal["scan_as_of"] = late.isoformat()
        self.assertEqual(score_signal(self.db, signal, late)["status"], "ineligible")
        with self.assertRaises(ValueError):
            score_signal(self.db, signal, last_window)

    def test_weekend_or_session_mismatch_is_ineligible(self):
        for day in ("2026-11-27", "2026-11-29"):
            result = score_signal(self.db, {**self.signal, "session": day}, END)
            self.assertEqual(result["status"], "ineligible")
