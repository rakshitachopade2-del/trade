"""Fictional opening prices and isolated SQLite archives. No market requests."""

from contextlib import closing
from datetime import datetime, timedelta
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from backend.app import live_scanner as live, opening_moves as moves, sector_data
from backend.app.loader import IST


OPEN = datetime(2026, 12, 16, 9, 15, tzinfo=IST)
PRIOR = OPEN - timedelta(days=1)
ROSTER = b"""Symbol,Series,Industry,ISIN Code
A,EQ,Fictional,IN001
B,EQ,Fictional,IN002
C,EQ,Fictional,IN003
D,EQ,Fictional,IN004
E,EQ,Other,IN005
"""


def bars(start, opening, closes):
    data = []
    for price in closes:
        end = start + live.INTERVAL
        data.append((start.isoformat(), end.isoformat(), opening, max(opening, price),
                     min(opening, price), price, 10))
        start, opening = end, price
    return data


class OpeningMovesTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "synthetic.sqlite"
        self.enterContext(patch.object(live, "read_brief", return_value={"status": "not_run"}))

    def sectors(self, seen=OPEN):
        self.assertTrue(sector_data.ensure_sector_roster(self.path, fetch=lambda: ROSTER, clock=lambda: seen))

    def capture(self, count=1, *, a_open=102, checked=True, ex=None, prior=True, delay=20):
        end = OPEN + count * live.INTERVAL
        seen = end + timedelta(seconds=delay)
        tokens = dict(zip("ABCDEF", range(1, 7)))
        live.save_membership(self.path, OPEN.date(), OPEN, tokens)
        batches, reference_batches = {}, {}
        for symbol, token in tokens.items():
            opening = a_open if symbol == "A" else 100
            closes = {"A": [104.04, 103, 100.98, 107], "E": [120] * 4}.get(symbol, [100] * 4)
            batches[symbol] = token, bars(OPEN, opening, closes[:count])
            reference_batches[symbol] = token, live.timestamp(OPEN), bars(PRIOR, 100, [100] * 75)
        evidence = dict(session_date=PRIOR.date().isoformat(), completed_bars=75, available_at=live.timestamp(OPEN),
                        first_start=PRIOR.isoformat(), last_end=PRIOR.replace(hour=15, minute=30).isoformat())
        actions = dict(status="checked" if checked else "unavailable", observed_at=OPEN.isoformat(),
                       symbols=[ex] if ex else [], source="Synthetic fixture")
        return live.save_scan(
            self.path, end, seen, PRIOR.date(), OPEN,
            dict.fromkeys(tokens, "warming_up" if prior else "missing_previous_session"), [],
            {k: rows[-1][5] for k, (_, rows) in batches.items()},
            dict.fromkeys(tokens, live.timestamp(seen)), actions, input_batches=batches,
            previous_evidence=evidence if prior else None, reference_batches=reference_batches if prior else None)

    def windows(self, scan):
        result = moves.build(self.path, scan)
        self.assertEqual(result["rule_version"], moves.RULE)
        json.dumps(result, allow_nan=False)
        return result["windows"]

    def test_first_bar_already_ranks_sector_and_absolute_moves_independently(self):
        self.sectors()
        scan = self.capture()
        files = {p: p.read_bytes() for p in self.root.iterdir()}
        early = self.windows(scan)
        self.assertEqual(files, {p: p.read_bytes() for p in self.root.iterdir()})
        self.assertEqual(early["first_15"]["status"], "waiting")
        self.assertEqual(early["gap"]["end"], OPEN.isoformat())
        self.assertEqual(early["gap"]["start"], PRIOR.replace(hour=15, minute=30).isoformat())
        self.assertEqual(early["gap"]["sector_top"][0]["stock_return_pct"], 2)
        since = early["since_open"]
        self.assertEqual((since["total"], since["compared"], since["over_1pp"]), (6, 4, 1))
        self.assertEqual([r["symbol"] for r in since["sector_top"]], list("ABCD"))
        self.assertEqual([r["symbol"] for r in since["stock_top"]], list("EABCD"))
        self.assertIsNone(since["stock_top"][0]["sector_excess_pp"])
        first = since["sector_top"][0]
        self.assertEqual((first["sector_peer_count"], first["sector_return_pct"], first["sector_excess_pp"]),
                         (3, 0, 2))
        self.assertAlmostEqual(since["sector_top"][1]["sector_excess_pp"], -2 / 3)
        self.assertEqual(scan["relative_moves"]["peer_universe_size"], 0)

    def test_first_15_freezes_with_sector_version_and_ignores_later_candle_corrections(self):
        early = self.capture()
        self.sectors(OPEN + 2 * live.INTERVAL)
        first = self.capture(3)
        later = self.capture(4, a_open=99)
        at_open = self.windows(early)
        self.assertIsNone(at_open["since_open"]["sector_as_of"])
        self.assertEqual(at_open["since_open"]["stock_top"][1]["stock_return_pct"], 2)
        self.assertEqual(at_open["first_15"]["status"], "waiting")
        latest = self.windows(later)
        fixed = latest["first_15"]
        self.assertEqual(fixed, self.windows(first)["first_15"])
        self.assertEqual(fixed["as_of"], first["as_of"])
        self.assertEqual(fixed["sector_top"][0]["stock_return_pct"], -1)
        self.assertEqual(fixed["over_1pp"], 1)
        self.assertEqual(latest["since_open"]["sector_top"][0]["start_price"], 99)
        self.assertEqual(latest["since_open"]["sector_top"][0]["end_price"], 107)

    def test_late_start_cannot_claim_an_earlier_observation_or_use_later_prices(self):
        saved = self.capture(4)
        first = self.windows(saved)["first_15"]
        self.assertEqual(first["as_of"], saved["as_of"])
        self.assertEqual(first["end"], OPEN.replace(minute=30).isoformat())
        self.assertIn("later", first["message"])
        self.assertEqual(first["stock_top"][1]["end_price"], 100.98)

    def test_missing_prior_and_ex_date_do_not_poison_the_other_stocks(self):
        self.sectors()
        view = self.windows(self.capture(ex="D", prior=False))
        self.assertEqual(view["gap"]["status"], "unavailable")
        since = view["since_open"]
        self.assertEqual((since["total"], since["compared"]), (5, 0))
        self.assertEqual(since["sector_top"], [])
        self.assertNotIn("D", [r["symbol"] for r in since["stock_top"]])
        self.assertEqual(since["stock_top"][1]["sector_peer_count"], 2)
        self.assertIsNone(since["stock_top"][1]["sector_return_pct"])

    def test_no_capture_no_action_check_or_stale_publication(self):
        waiting = self.windows(live.empty_snapshot())
        self.assertTrue(all(w["status"] == "waiting" for w in waiting.values()))
        self.assertFalse(self.path.exists())
        for scan in (self.capture(checked=False), self.capture(2, delay=300)):
            self.assertEqual(self.windows(scan)["since_open"]["total"], 0)

    def test_paper_inputs_validate_eligibility_versions_prices_and_receipt_times(self):
        scan = self.capture(3)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.row_factory = sqlite3.Row
            sectors = dict.fromkeys("ABCDEF", "Fictional")
            metrics = moves.comparisons(moves.inputs(db, scan, sectors))
            self.assertIsInstance(metrics["A"]["sector_excess_pp"], Decimal)
            self.assertEqual(metrics["A"]["sector_peer_count"], 5)
            db.execute("UPDATE workspace_scans SET receipts=json_set(receipts,'$.A',?),prices=json_set(prices,'$.B',?)",
                       ((OPEN + timedelta(days=1)).isoformat(), 1000))
            db.execute("DELETE FROM scan_candle_versions WHERE symbol='C' AND bar_start=?", (OPEN.isoformat(),))
            db.execute("UPDATE scan_candle_versions SET source='wrong' WHERE symbol='D'")
            db.execute("UPDATE scan_candle_versions SET available_at=? WHERE symbol='E' AND bar_start=?",
                       ((OPEN + timedelta(days=1)).isoformat(), OPEN.isoformat()))
            self.assertEqual(list(moves.inputs(db, scan, sectors)), ["F"])
            db.execute("UPDATE universe_snapshots SET source='wrong'")
            self.assertEqual(moves.inputs(db, scan, sectors), {})

    def test_preview_is_a_separate_observation_with_no_fake_prior_timestamp(self):
        end = OPEN + timedelta(seconds=20)
        prices = {"A": dict(opening=110, last=99, prior_close=100, prior_end=None, receipt=end.isoformat())}
        params = dict(as_of=end.isoformat(), end=end, roster=None, universe_as_of=OPEN.isoformat(),
                      actions_as_of=OPEN.isoformat())
        gap = moves.summary("gap", prices, preview=True, **params)
        since = moves.summary("since_open", prices, preview=True, **params)
        self.assertEqual((gap["start"], gap["end"], gap["stock_top"][0]["stock_return_pct"]),
                         (None, end.isoformat(), 10))
        self.assertEqual(since["stock_top"][0]["stock_return_pct"], -10)
        self.assertEqual(since["start"], OPEN.isoformat())
        self.assertEqual(moves.summary("gap", prices, **params)["total"], 0)
        prices["A"]["receipt"] = (end + timedelta(seconds=1)).isoformat()
        self.assertEqual(moves.summary("gap", prices, preview=True, **params)["total"], 0)
        with self.assertRaises(ValueError):
            moves.summary("first_15", prices, preview=True, **params)
