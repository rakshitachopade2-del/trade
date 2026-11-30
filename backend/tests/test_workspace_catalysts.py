"""Fictional intraday prices and filings verify the joins without contacting a live service."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from backend.app import catalyst_sources, catalyst_watch, exchange_brief, live_scanner, workspace_catalysts as join
from backend.app.loader import IST

END = datetime(2026, 11, 30, 10, tzinfo=IST)
SEEN = END + timedelta(minutes=1)
RECHECK = SEEN + timedelta(minutes=1)
START = END - timedelta(minutes=30)


def snapshot():
    return {
        "as_of": RECHECK.isoformat(), "bar_end": END.isoformat(), "replay_origin": {"source_as_of": SEEN.isoformat()},
        "ranked": [{"symbol": "CHART", "bars": [{"bar_end": (START + i * timedelta(minutes=5)).isoformat(),
                     "available_at": SEEN.isoformat(), "close": 100 + i} for i in range(7)]}],
        "relative_moves": {
            "market": {"status": "observed", "period_start": START.isoformat(), "bar_end": END.isoformat(),
                       "available_at": SEEN.isoformat(), "first_close": 100, "last_close": 101},
            "ranked": [{"symbol": "PEER", "excess_pp": 7, "nifty_excess_pp": 1.25}],
            "market_outliers": [{"symbol": "MOVE", "excess_pp": 2.5}],
        },
    }


class WorkspaceCatalystTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "filings.sqlite3"

    def test_point_in_time_quarterly_verification_and_benchmark(self):
        with closing(exchange_brief.connect(self.path)) as db, db:
            row = {"confirmed": True, "title": "Quarterly financial results filed", "symbol": "MOVE",
                   "published_at": (START - timedelta(minutes=10)).isoformat(), "available_at": RECHECK.isoformat(),
                   "source": "Synthetic test filing", "source_url": "https://example.test/filing"}
            db.execute("INSERT INTO notices VALUES (?,?)", ("q", json.dumps(row)))
            db.execute("INSERT INTO notices VALUES (?,?)", ("date-only", json.dumps({**row, "published_at": None})))
        scan = snapshot()
        result = join.review_scan(scan, path=self.path, review_at=RECHECK)
        move = result["relative_moves"]["market_outliers"][0]["catalyst"]
        self.assertEqual(move["observed_at"], SEEN.isoformat())
        self.assertEqual(move["evidence"], [])
        self.assertEqual(move["later_review"]["status"], "specific_event")
        self.assertEqual([i["id"] for i in move["later_review"]["evidence"]], ["q"])
        self.assertEqual(result["relative_moves"]["ranked"][0]["catalyst"]["excess_pp"], 1.25)
        self.assertEqual(result["ranked"][0]["catalyst"]["excess_pp"], 5.0)
        self.assertNotIn("catalyst", scan["ranked"][0])

    def test_unverifiable_or_future_nifty_or_chart_bars_withhold_size(self):
        for change in ("bad_bar", "late_market", "wrong_interval"):
            scan = snapshot()
            if change == "bad_bar":
                scan["ranked"][0]["bars"][1]["available_at"] = RECHECK.isoformat()
            else:
                market = scan["relative_moves"]["market"]
                market["available_at" if change == "late_market" else "period_start"] = RECHECK.isoformat()
            result = join.review_scan(scan, path=self.path)
            self.assertIsNone(result["ranked"][0]["catalyst"]["excess_pp"])
            self.assertIsNone(result["ranked"][0]["catalyst"]["review_flag"])
            expected_change = None if change == "bad_bar" else 6.0
            self.assertEqual(result["ranked"][0]["catalyst"]["stock_return_pct"], expected_change)

    def test_news_labels_use_absolute_stock_direction(self):
        for stock, nifty in ((0.5, 1.75), (-0.25, -1.75)):
            with self.subTest(stock=stock, nifty=nifty):
                scan = snapshot()
                scan["relative_moves"]["market"]["last_close"] = 100 + nifty
                scan["relative_moves"]["market_outliers"] = [
                    {"symbol": "MOVE", "excess_pp": stock - nifty, "stock_return_pct": stock},
                ]
                result = join.review_scan(scan, path=self.path)
                context = result["relative_moves"]["market_outliers"][0]["catalyst"]
                self.assertEqual((context["stock_return_pct"], context["excess_pp"]), (stock, stock - nifty))

    def test_cache_failure_preserves_chart_and_retries_archival(self):
        with patch.object(catalyst_sources, "read_evidence", side_effect=sqlite3.OperationalError):
            result = join.review_scan(snapshot(), path=self.path)
            self.assertEqual(result["ranked"][0]["catalyst"]["coverage_status"], "unavailable")
            with self.assertRaises(sqlite3.OperationalError):
                join.review_scan(snapshot(), path=self.path, require_cache=True)

    def test_worker_archives_original_decisions_idempotently(self):
        candles = Path(self.temp.name) / "cash.sqlite"
        scan = snapshot()
        with closing(live_scanner.open_store(candles)) as db, db:
            db.execute("INSERT INTO workspace_scans VALUES (?,?,?,?,?,?)",
                       (scan["as_of"], scan["bar_end"], json.dumps(scan), "[]", "{}", "{}"))
        for _ in range(2):
            cursor = catalyst_watch.save_new_reviews(candles, self.path, END.date(), RECHECK + timedelta(seconds=1))
            self.assertEqual(cursor, scan["as_of"])
        with closing(sqlite3.connect(self.path)) as db:
            saved = [json.loads(r[0]) for r in db.execute("SELECT data FROM move_catalyst_decisions")]
        self.assertEqual(len(saved), 3)
        self.assertTrue(all(row["observed_at"] == SEEN.isoformat() and row["later_review"] is None for row in saved))

    def test_archive_keeps_original_and_subsequent_filing_separate(self):
        candles = Path(self.temp.name) / "cash.sqlite"
        scan = snapshot()
        later = RECHECK + timedelta(minutes=5)
        with closing(live_scanner.open_store(candles)) as cash, cash:
            cash.execute("INSERT INTO workspace_scans VALUES (?,?,?,?,?,?)",
                         (scan["as_of"], scan["bar_end"], json.dumps(scan), "[]", "{}", "{}"))
        with closing(exchange_brief.connect(self.path)) as news, news:
            row = dict(symbol="MOVE", title="Quarterly financial results filed", confirmed=True,
                       source="Synthetic filing", source_url="https://example.test/financials",
                       published_at=START.isoformat(), available_at=later.isoformat())
            news.execute("INSERT INTO notices VALUES (?,?)", ("verified", json.dumps(row)))
        for _ in range(2):
            catalyst_watch.save_new_reviews(candles, self.path, END.date(), later, scan["as_of"], news_at=later)
        with closing(sqlite3.connect(self.path)) as news:
            rows = news.execute("SELECT data FROM move_catalyst_reviews").fetchall()
            original = news.execute("SELECT data FROM move_catalyst_decisions WHERE symbol='MOVE'").fetchone()
        self.assertEqual(len(rows), 1)
        self.assertEqual(json.loads(rows[0][0])["evidence"][0]["id"], "verified")
        self.assertIsNone(json.loads(original[0])["later_review"])
