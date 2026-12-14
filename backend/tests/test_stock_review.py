"""Synthetic captures in isolated local stores. No exchange, broker or model access."""

from contextlib import closing
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import exchange_brief, kite_capture_data, live_scanner as live, sector_data, stock_review
from backend.app.live_relative import observed_market
from backend.app.loader import IST, parse_timestamp
from backend.app.main import app

OPEN = datetime(2026, 12, 14, 9, 15, tzinfo=IST)
PRIOR = OPEN - timedelta(days=3)
END = OPEN + 21 * live.INTERVAL
SEEN = END + timedelta(seconds=20)
URL = "/api/workspace/stock-review"


def bars(opening, count, last=100):
    result = []
    for i in range(count):
        start = opening + i * live.INTERVAL
        price = last if i == count - 1 else 100
        result.append((start.isoformat(), (start + live.INTERVAL).isoformat(), price, price, price, price, 42))
    return result


class StockReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path, self.brief = self.root / "prices.sqlite", self.root / "brief.sqlite"
        self.now = SEEN + timedelta(seconds=20)
        for mod in (live, kite_capture_data):
            self.enterContext(patch.object(mod, "DATABASE", self.path))
        self.enterContext(patch.object(exchange_brief, "database", return_value=self.brief))
        self.enterContext(patch.object(stock_review, "clock", side_effect=lambda: self.now))
        self.client = TestClient(app, base_url="http://127.0.0.1")

    def capture(self, count=21, ex=None, checked=True, sector_at=OPEN):
        end = OPEN + count * live.INTERVAL
        seen = end + timedelta(seconds=20)
        received = seen - timedelta(seconds=5)
        prices = dict(A=100, B=100, C=100, D=101.5, E=100)
        tokens = dict(zip(prices, range(1, 6)))
        live.save_membership(self.path, OPEN.date(), OPEN, tokens)
        stock_list = "Symbol,Series,Industry,ISIN Code\n" + "".join(f"{s},EQ,Fictional,IN{s}\n" for s in "ABCD")
        self.assertTrue(sector_data.ensure_sector_roster(self.path, fetch=lambda: stock_list.encode(),
                                                       clock=lambda: sector_at))
        actions = dict(status="checked" if checked else "unavailable", symbols=[ex] if ex else [],
                       observed_at=OPEN.isoformat(), source="Synthetic")
        reference = dict(session_date=PRIOR.date().isoformat(), completed_bars=75, available_at=live.timestamp(OPEN),
                         first_start=PRIOR.isoformat(), last_end=PRIOR.replace(hour=15, minute=30).isoformat())
        batches, old, coverage, ranked = {}, {}, {}, []
        for s, token in tokens.items():
            current = bars(OPEN, count, prices[s])
            batches[s] = token, current
            lo, hi, close = (109, 111, 110) if s == "A" else (98, 102, 100)
            previous = [(a, b, close, hi, lo, close, vol) for a, b, *_, vol in bars(PRIOR, 75)]
            old[s] = token, live.timestamp(OPEN), previous
            status, setup, _ = live.assess_stock(s, token, current, (PRIOR.date(), hi, lo, OPEN), end, received)
            coverage[s] = "known_ex_date" if s == ex else status
            if setup and s != ex:
                ranked.append(setup)
        live.save_scan(self.path, end, seen, PRIOR.date(), OPEN, coverage, ranked, prices,
                       {s: live.timestamp(received) for s in tokens}, actions, input_batches=batches,
                       previous_evidence=reference, reference_batches=old,
                       market_context=observed_market(bars(OPEN, count), 77, end, seen))

    def filings(self, known=OPEN):
        stamp = known.isoformat()
        names = dict(observed_at=stamp, names={"A": "Fictional Bank", "NO": "Outside universe"})
        event = dict(status="scheduled", event_date=OPEN.date().isoformat(),
                     source_url="https://example.test/filing", available_at=stamp, symbol="A")
        brief = dict(exchange_brief.base(known), as_of=stamp, status="partial", events=[event])
        filing = dict(event, confirmed=True, published_at=stamp, source="Synthetic",
                      title="Quarterly financial results announced")
        with closing(exchange_brief.connect(self.brief)) as db, db:
            db.execute("CREATE TABLE catalyst_rosters(day TEXT PRIMARY KEY,observed_at TEXT,data TEXT)")
            db.execute("INSERT INTO catalyst_rosters VALUES (?,?,?)",
                       (known.date().isoformat(), stamp, json.dumps(names)))
            db.execute("INSERT INTO runs VALUES (?,?)", (stamp, json.dumps(brief)))
            db.execute("INSERT INTO notices VALUES (?,?)", ("filing", json.dumps(filing)))
            late = dict(filing, symbol="B", available_at=self.now.isoformat())
            db.execute("INSERT INTO notices VALUES (?,?)", ("late", json.dumps(late)))

    def read(self, symbol="", **params):
        response = self.client.get(URL + ("/" + symbol if symbol else ""), params=params)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_missing_today_and_invalid_pins_never_start_collection(self):
        self.assertEqual(self.read()["data"], [])
        self.assertEqual(self.client.get(URL + "/A").status_code, 404)
        for bad in ["invalid", "2026-12-14", (self.now + live.INTERVAL).isoformat()]:
            self.assertEqual(self.client.get(URL, params={"as_of": bad}).status_code, 422)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_unranked_issuer_full_prices_and_public_evidence_are_read_only(self):
        self.capture()
        self.filings()
        before = {f: f.read_bytes() for f in self.root.iterdir()}
        listing = self.read()
        self.assertEqual(listing["data"][0], {"symbol": "A", "name": "Fictional Bank"})
        self.assertEqual(len(listing["data"]), 5)
        self.assertEqual(self.client.get(URL + "/NO").status_code, 404)
        report = self.read("a")
        s = report["data"]
        self.assertEqual([report["at"], report["analyzedAt"]], [live.timestamp(SEEN), live.timestamp(self.now)])
        self.assertEqual([s["name"], s["symbol"]], ["Fictional Bank", "A"])
        self.assertEqual([s["chart"], s["large"]], [None, None])
        self.assertIn("below the prior low", s["chartReason"])
        self.assertIn("-0.50 pp", s["sectorReason"])
        self.assertAlmostEqual(s["returns"][0], -1000 / 110)
        self.assertEqual(s["returns"][1], 0)
        self.assertEqual([s["low"], s["high"], s["prior"]], [109, 111, 110])
        self.assertEqual(s["group"], [[0.5, 0], [0.5, 0]])
        self.assertEqual(s["peers"], list("BCD"))
        self.assertEqual(s["sessionPeers"], list("BCD"))
        self.assertEqual([s["gap"], report["nifty"]], [-0.5, 0])
        self.assertEqual(len(s["candles"]), 21)
        self.assertEqual(s["candles"][-1]["volume"], 42)
        self.assertEqual(s["candles"][-1]["bar_end"], END.isoformat())
        self.assertEqual([s["rsi"], s["bb"]["middle"]], [50, 100])
        self.assertEqual([r["label"] for r in s["tf"]], ["15m", "30m", "1h", "4h", "1w", "1mo"])
        self.assertEqual([s["tf"][0]["pct"], s["tf"][-1]["pct"]], [0, None])
        self.assertEqual(report["earningsStatus"], "partial")
        self.assertEqual(report["events"][0]["status"], "scheduled")
        self.assertEqual(s["newsAt"], OPEN.isoformat())
        self.assertEqual(s["url"], "https://example.test/filing")
        other = self.read("B")
        self.assertIsNone(other["data"]["newsAt"])
        self.assertEqual(other["events"], [])
        self.assertEqual({f: f.read_bytes() for f in self.root.iterdir()}, before)
        with closing(sqlite3.connect(self.brief)) as db, db:
            db.execute("UPDATE notices SET data=json_remove(data, '$.available_at')")
        missing = self.read("A")["data"]
        self.assertEqual([missing["coverage"], missing["title"], missing["last"]], ["unavailable", None, 100])

    def test_ranked_matches_screens_and_unmapped_stays_unknown(self):
        self.capture()
        report = self.read("D")
        s = report["data"]
        self.assertEqual([s["chart"], s["large"], s["niftyRank"]], [1, 1, 1])
        self.assertEqual([s["gap"], s["returns"][1], s["rsi"]], [1.5, 1.5, 100])
        self.assertEqual(s["coverage"], "unavailable")
        self.assertEqual(report["earningsStatus"], "not_run")
        unmapped = self.read("E")["data"]
        self.assertIsNone(unmapped["sector"])
        self.assertEqual(unmapped["group"], [[None, None], [None, None]])
        self.assertIsNone(unmapped["gap"])

    def test_receipt_pin_and_late_rosters(self):
        self.capture(sector_at=self.now)
        self.filings(known=self.now)
        with closing(sqlite3.connect(self.path)) as db, db:
            live.save_inputs(db, "A", 1, live.timestamp(SEEN - timedelta(seconds=1)), bars(OPEN, 21, 555))
        self.assertEqual(self.read(as_of=END.isoformat())["data"], [])
        self.now += timedelta(days=1)
        self.assertEqual(self.read()["state"], "waiting")
        self.assertEqual(parse_timestamp(self.read()["previousCapture"]), SEEN)
        self.assertIsNone(self.read(as_of=self.now.isoformat())["previousCapture"])
        self.assertEqual(self.client.get(URL + "/A").status_code, 404)
        report = self.read("A", as_of=SEEN.isoformat())
        self.assertIsNone(report["freshness"])
        self.assertIsNone(report["classification"])
        self.assertIsNone(report["namesAt"])
        s = report["data"]
        self.assertEqual([s["last"], s["tf"][0]["pct"]], [100, 0])
        self.assertEqual([s["name"], s["sector"], s["title"]], ["A", None, None])

    def test_missing_prior_bar_changes_only_the_longer_window(self):
        self.capture()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM scan_candle_versions WHERE symbol='B' AND bar_start=?", (PRIOR.isoformat(),))
        s = self.read("A")["data"]
        self.assertEqual(s["group"], [[None, None], [0.5, 0]])
        self.assertEqual(s["sessionPeers"], list("CD"))
        self.assertIsNone(self.read("B")["data"]["prior"])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE workspace_scans SET payload=json_remove(payload,'$.previous_session_evidence.last_end')")
        self.assertEqual(self.read("D")["data"]["returns"], [None, 1.5])

    def test_missing_current_bar_cannot_inherit_rank_or_values(self):
        self.capture()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM scan_candle_versions WHERE symbol='D' AND bar_start=?", (OPEN.isoformat(),))
        s = self.read("D")["data"]
        self.assertEqual([s["chart"], s["large"], s["last"], s["gap"], s["rsi"]], [None] * 5)
        self.assertEqual(s["candles"], [])
        self.assertEqual(self.read("A")["data"]["group"], [[None, None], [None, None]])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE universe_snapshots SET members_json=json_remove(members_json,'$.D')")
        self.assertEqual(self.client.get(URL).status_code, 503)

    def test_ex_date_and_warmup_do_not_manufacture_comparisons(self):
        self.capture(count=2, ex="A")
        report = self.read("A")
        s = report["data"]
        self.assertTrue(report["exDate"])
        self.assertIn("ex-date", s["chartReason"])
        self.assertEqual([s["bb"], s["rsi"], s["prior"], report["nifty"]], [None] * 4)
        self.assertEqual(s["returns"], [None, None])
        early = self.read("B")["data"]
        self.assertEqual(early["returns"], [0, None])
        self.assertIn("20 completed", early["chartReason"])

    def test_unverified_action_check_withholds_prior_baseline(self):
        self.capture(checked=False)
        report = self.read("D")
        self.assertIsNone(report["exDate"])
        self.assertEqual(report["data"]["returns"], [None, 1.5])
        self.assertIsNone(report["data"]["chart"])
