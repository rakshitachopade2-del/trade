"""Offline capture tests. All instrument identities, times and prices are synthetic."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.app.kite_capture_data import CAPTURE_VERSION, CheckError, save_candles
from backend.app.loader import IST

FIRST = datetime(2026, 11, 30, 9, 15, tzinfo=IST)
SESSION = FIRST.date()
ELIGIBLE = FIRST - timedelta(minutes=1)
FIVE = timedelta(minutes=5)


def candle(offset=0, close=100):
    return [(FIRST + offset * FIVE).isoformat(), 99, 105, 97, close, 1000]


class CaptureDataTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "subdir" / "test.sqlite"

    def save(self, rows, requested=FIRST + FIVE, received=None, eligible=ELIGIBLE, **options):
        return save_candles(self.path, "FICTIONAL", 123, SESSION, rows, requested,
                            received or requested + timedelta(seconds=1), eligible, **options)

    def query(self, sql, params=()):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute(sql, params).fetchall()

    def test_receipt_after_boundary_cannot_complete_forming_bar_or_fill_gaps(self):
        request = FIRST + 3 * FIVE - timedelta(milliseconds=25)
        receipt = request + timedelta(seconds=1)
        self.assertEqual(self.save([candle(), candle(2)], request, receipt), (1, 1))
        record, = self.query("""
            SELECT bar_start, bar_end, available_at, eligibility_observed_at, instrument_token,
                   symbol, source, eligibility_source, capture_version, session_date, requested_at
            FROM candle_observations""")
        self.assertEqual(record[:6], (FIRST.isoformat(), (FIRST + FIVE).isoformat(), receipt.isoformat(),
                                     ELIGIBLE.isoformat(), 123, "FICTIONAL"))
        self.assertIn("/123/5minute", record[6])
        self.assertIn("/instruments/NFO", record[7])
        self.assertEqual(record[8:], (CAPTURE_VERSION, SESSION.isoformat(), request.isoformat()))
        self.assertEqual(self.query("SELECT count(*) FROM candle_observations WHERE available_at <= ?",
                                    (request.isoformat(),)), [(0,)])
        self.assertEqual(self.save([candle(), candle(2)], FIRST + 3 * FIVE), (2, 1))

    def test_common_batch_cutoff_preserves_actual_request_time(self):
        request = FIRST + 2 * FIVE
        self.assertEqual(self.save([candle(), candle(1)], request, complete_through=FIRST + FIVE), (1, 1))
        self.assertEqual(self.query("SELECT requested_at FROM candle_observations"), [(request.isoformat(),)])
        self.assertEqual(self.save([candle(), candle(1)], FIRST + FIVE, complete_through=request), (1, 1))

    def test_asof_revisions_and_unchanged_repeats_including_out_of_order_writes(self):
        first = FIRST + FIVE
        middle = first + timedelta(seconds=10)
        last = middle + timedelta(seconds=10)
        for request in (first, last):
            self.save([candle()], request)
        self.assertEqual(self.query("SELECT count(*) FROM candle_observations"), [(1,)])
        self.assertEqual(self.save([candle(close=101)], middle), (1, 1))
        self.assertEqual(self.save([candle(close=101)], middle), (1, 0))  # exact retry
        self.assertEqual(self.save([candle()], last + timedelta(seconds=10)), (1, 0))
        self.assertEqual(self.query("SELECT close FROM candle_observations ORDER BY available_at"),
                         [(100,), (101,), (100,)])
        self.assertEqual(self.query("SELECT available_at FROM candle_observations ORDER BY available_at"),
                         [((request + timedelta(seconds=1)).isoformat(),) for request in (first, middle, last)])

    def test_conflicting_receipt_rolls_back_entire_symbol(self):
        request = FIRST + 2 * FIVE
        self.save([candle(1)], request)
        with self.assertRaisesRegex(CheckError, "Conflicting"):
            self.save([candle(), candle(1, close=101)], request)
        self.assertEqual(self.query("SELECT bar_start, close FROM candle_observations"),
                         [((FIRST + FIVE).isoformat(), 100,)])

    def test_invalid_session_rows_are_rejected_atomically(self):
        rows = [
            [candle(), candle()], [candle(1), candle()], [candle(-1)], [candle(75)], [None],
            [candle()[:-1]], [[FIRST.replace(second=1).isoformat(), *candle()[1:]]],
            [[FIRST.replace(tzinfo=None).isoformat(), *candle()[1:]]],
            [[(FIRST - timedelta(days=1)).isoformat(), *candle()[1:]]],
        ]
        for col, value in ((1, False), (1, float("nan")), (2, float("inf")), (2, 96),
                           (4, 200), (5, -1), (5, 1.0), (5, 2**63)):
            bad = candle(1)
            bad[col] = value
            rows.append([candle(), bad])
        for batch in rows:
            with self.subTest(batch=batch), self.assertRaises(CheckError):
                self.save(batch, FIRST + 75 * FIVE)
        self.assertFalse(self.path.exists())

    def test_only_aware_same_session_observations_with_causal_times(self):
        request = FIRST + FIVE
        cases = [
            dict(requested=request.replace(tzinfo=None)),
            dict(received=request - timedelta(seconds=1)),
            dict(eligible=request + timedelta(seconds=1)),
            dict(eligible=ELIGIBLE - timedelta(days=1)),
            dict(requested=request + timedelta(days=1)),
            dict(complete_through=request.replace(tzinfo=None)),
        ]
        for kwargs in cases:
            with self.subTest(kwargs=kwargs), self.assertRaises(CheckError):
                self.save([candle()], **kwargs)
        self.assertEqual(self.save([candle(74)], (FIRST + 75 * FIVE).astimezone(timezone.utc)), (1, 1))
