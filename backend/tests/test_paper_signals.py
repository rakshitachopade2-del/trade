"""Point-in-time paper signal tests against synthetic SQLite observations."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

from backend.app import exchange_brief, live_scanner as live, paper_signals as trial
from backend.app.kite_capture_data import CASH_FEED, INTERVAL, SOURCE
from backend.app.live_relative import INDEX_NAME
from backend.app.loader import IST
from backend.app.relative_moves import RULE_VERSION as RELATIVE_RULE


DAY = date(2026, 11, 30)
OPEN = datetime(2026, 11, 30, 9, 15, tzinfo=IST)
END = OPEN + 20 * INTERVAL
SEEN = END + timedelta(minutes=1)
PUBLISHED = SEEN + timedelta(minutes=1)
TOKEN = 11
SYMBOL = "SYNTHETIC"


class SignalTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.cash = Path(directory) / "cash.sqlite"
        self.news = Path(directory) / "news.sqlite"
        live.save_membership(self.cash, DAY, OPEN, {SYMBOL: TOKEN})
        self.bars = []
        for i in range(20):
            start = OPEN + i * INTERVAL
            price = 108.0 if i == 19 else 100.0
            self.bars.append((start.isoformat(), (start + INTERVAL).isoformat(), price, price, price, price, 10))
        prior = DAY - timedelta(days=3), 110, 90, OPEN
        _, level, _ = live.assess_stock(SYMBOL, TOKEN, self.bars, prior, END, SEEN)
        self.market = {"status": "observed", "name": INDEX_NAME, "period_start": (END - 6 * INTERVAL).isoformat(),
                       "bar_end": END.isoformat(), "available_at": SEEN.isoformat(),
                       "first_close": 200, "last_close": 200, "return_pct": 0, "source": "Synthetic Nifty"}
        outlier = {"symbol": SYMBOL, "stock_return_pct": 8, "benchmark_return_pct": 0, "excess_pp": 8}
        self.scan = {
            "session_date": DAY.isoformat(), "as_of": live.timestamp(PUBLISHED), "bar_end": live.timestamp(END),
            "source": CASH_FEED, "state": "current", "rule_version": live.RULE, "universe_observed_at": live.timestamp(OPEN),
            "corporate_actions": {"status": "checked", "observed_at": OPEN.isoformat(), "source": "Synthetic actions", "symbols": []},
            "replay_origin": {"source_as_of": live.timestamp(SEEN), "schedule_observed_at": OPEN.isoformat()},
            "coverage": {SYMBOL: "qualified"}, "ranked": [dict(level, rank=1)],
            "relative_moves": {"rule_version": RELATIVE_RULE, "market": self.market, "ranked": [], "market_outliers": [outlier]},
        }
        with closing(live.open_store(self.cash)) as db, db:
            live.save_inputs(db, SYMBOL, TOKEN, live.timestamp(SEEN), self.bars)

    def save(self, published=PUBLISHED):
        self.scan["as_of"] = live.timestamp(published)
        with closing(sqlite3.connect(self.cash)) as db, db:
            db.execute("INSERT INTO workspace_scans VALUES (?,?,?,?,?,?)",
                       (self.scan["as_of"], self.scan["bar_end"], json.dumps(self.scan), "[]", "{}",
                        json.dumps({SYMBOL: live.timestamp(SEEN)})))

    def signals(self, cutoff=None):
        return trial.freeze_signals(self.cash, self.news, DAY, cutoff or END + timedelta(hours=1))

    def test_publication_and_news_have_separate_clocks_and_first_appearance_is_stable(self):
        self.save()
        later = PUBLISHED + timedelta(seconds=1)
        self.save(later)
        with closing(exchange_brief.connect(self.news)) as db, db:
            for key, available in (("public_in_time", SEEN), ("seen_after_raw", PUBLISHED)):
                data = {"symbol": SYMBOL, "confirmed": True, "title": "Quarterly financial results filed",
                        "published_at": OPEN.isoformat(), "available_at": available.isoformat(),
                        "source": "Synthetic filing", "source_url": "https://example.test/" + key}
                db.execute("INSERT INTO notices VALUES (?,?)", (key, json.dumps(data)))
        self.assertEqual(self.signals(SEEN), [])
        rows = self.signals(PUBLISHED)
        self.assertEqual([(r["family"], r["signal_direction"]) for r in rows],
                         [("outlier", "long"), ("level", "short")])
        self.assertEqual(rows, self.signals(later))
        for r in rows:
            self.assertEqual(r["news_evidence_ids"], ["public_in_time"])
            self.assertEqual(r["news_kind"], "specific")
            self.assertEqual(r["scan_as_of"], live.timestamp(PUBLISHED))
            self.assertEqual(r["news_observed_at"], SEEN.isoformat())
            self.assertEqual(r["instrument_token"], TOKEN)

    def test_missing_news_keeps_price_signals_and_outlier_requires_real_market(self):
        self.scan["relative_moves"]["market"]["available_at"] = PUBLISHED.isoformat()
        self.save()
        rows = self.signals()
        self.assertEqual([(row["family"], row["news_kind"]) for row in rows], [("level", "unchecked")])

    def test_resuming_keeps_session_deduplication_and_publication_cursor(self):
        first = self.scan["relative_moves"].pop("market_outliers")
        self.save()
        self.scan["relative_moves"]["market_outliers"] = first
        later = PUBLISHED + timedelta(seconds=1)
        self.save(later)
        original = self.signals(PUBLISHED)
        seen = {(r["family"], r["symbol"]) for r in original}
        resumed = trial.freeze_signals(self.cash, self.news, DAY, later, after=PUBLISHED, seen=seen)
        self.assertEqual([r["family"] for r in original + resumed], ["level", "outlier"])
        self.assertEqual(original + resumed, self.signals(later))

    def test_unchecked_actions_and_exdates_exclude(self):
        self.scan["corporate_actions"]["status"] = "unknown"
        self.save()
        self.scan["corporate_actions"].update(status="checked", symbols=[SYMBOL])
        self.save(PUBLISHED + timedelta(seconds=1))
        self.assertEqual(self.signals(), [])

    def test_stale_publications_and_future_available_candles_cannot_trigger(self):
        self.save(END + INTERVAL)
        self.assertEqual(self.signals(), [])
        self.save(PUBLISHED)
        with closing(sqlite3.connect(self.cash)) as db, db:
            db.execute("UPDATE scan_candle_versions SET available_at=? WHERE bar_end=?",
                       (live.timestamp(PUBLISHED), END.isoformat()))
        self.assertEqual(self.signals(), [])

    def test_unverified_membership_unusable_and_other_rule_versions_ignored(self):
        self.scan["rule_version"] = "cash-level-review-live-v1"
        self.save()
        self.assertEqual(self.signals(), [])
        self.scan["rule_version"] = live.RULE
        self.save(PUBLISHED + timedelta(seconds=1))
        with closing(sqlite3.connect(self.cash)) as db, db:
            db.execute("UPDATE universe_snapshots SET members_json='{}'")
        self.assertEqual(self.signals(), [])


if __name__ == "__main__":
    unittest.main()
