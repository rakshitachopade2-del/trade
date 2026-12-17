"""Synthetic idea ledger checks. No market data."""

import sqlite3
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.ideas import ledger
from backend.tests.ideas_fixtures import at, intraday

RECORDED = at(11, 2)
LONG = {"verdict": "long", "entry": {"zone": [100.0, 101.0]}, "stop": 98.0, "targets": [106.0], "time_stop_sessions": 2}


def bar(day, hour, minute, o, h, l, c):
    start = at(hour, minute, day)
    return {"bar_start": start.isoformat(), "bar_end": (start + timedelta(minutes=5)).isoformat(),
            "open": o, "high": h, "low": l, "close": c, "volume": 100,
            "available_at": (start + timedelta(minutes=5, seconds=1)).isoformat()}


D1, D2, D3 = date(2026, 12, 4), date(2026, 12, 7), date(2026, 12, 8)
AS_OF = at(15, 31, D2)


def two_sessions(first, last):
    # Friday ends at 15:15 IST, Monday at 15:30. RECORDED is 11:02 on Friday.
    return intraday([first] * 72, D1)[22:] + intraday([last] * 75, D2)


class GradeTest(unittest.TestCase):
    def test_fill_then_target(self):
        bars = [bar(D1, 11, 5, 102, 102.5, 100.8, 101.0), bar(D1, 11, 10, 101, 106.2, 100.9, 106.0)]
        result = ledger.grade(LONG, bars, RECORDED, as_of=AS_OF)
        self.assertEqual((result["exit_reason"], result["entry_price"], result["exit_price"]), ("target", 101.0, 106.0))
        self.assertAlmostEqual(result["r_multiple"], 5 / 3)
        self.assertAlmostEqual(result["net_5bp_pct"], 100 * 5 / 101 - 0.05)

    def test_bar_touching_stop_and_target_counts_as_stop(self):
        bars = [bar(D1, 11, 5, 100.5, 106.5, 97.5, 104.0)]
        result = ledger.grade(LONG, bars, RECORDED, as_of=AS_OF)
        self.assertEqual((result["exit_reason"], result["r_multiple"]), ("stop", -1.0))

    def test_bars_before_recording_never_fill(self):
        early = [bar(D1, 10, 55, 100.5, 106.5, 100.2, 106.0)]  # Started before 11:02.
        later = [bar(D2, 15, 10, 110, 111, 109, 110.5)]
        self.assertIsNone(ledger.grade(LONG, early + later, RECORDED, as_of=AS_OF))  # Incomplete history.

    def test_time_stop_exit_and_not_filled(self):
        drift = two_sessions(101, 102.5)
        result = ledger.grade(LONG, drift, RECORDED, as_of=AS_OF)
        self.assertEqual((result["exit_reason"], result["exit_price"]), ("time", 102.5))
        away = two_sessions(104, 104)
        self.assertEqual(ledger.grade(LONG, away, RECORDED, as_of=AS_OF)["exit_reason"], "not_filled")

    def test_baseline_and_scorecard(self):
        bars = two_sessions(100, 102)
        rule = ledger.baseline("long", bars, RECORDED, 2, as_of=AS_OF)
        self.assertAlmostEqual(rule["gross_pct"], 2.0)
        self.assertIsNone(ledger.baseline("long", bars[:1], RECORDED, 2, as_of=AS_OF))
        win = ledger.grade(LONG, [bar(D1, 11, 5, 101, 106.2, 100.9, 106.0)], RECORDED, as_of=AS_OF)
        card = ledger.scorecard([win, ledger.NO_TRADE | {"filled": False}],
                                [{"ai": win, "rule": rule}, {"ai": ledger.NO_TRADE, "rule": rule}])
        self.assertEqual((card["ideas"], card["filled"], card["win_rate"]), (2, 1, 1.0))
        self.assertEqual(card["warning"], "Too few graded ideas to judge")
        self.assertAlmostEqual(card["comparison"]["rule_net_5bp_pct"], 1.95)
        self.assertAlmostEqual(card["comparison"]["opposite_net_5bp_pct"], -2.05)
        self.assertEqual(card["comparison"]["no_trade_pct"], 0.0)


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "ideas" / "ideas.sqlite3"
        self.pack = {"symbol": "AAA", "setup": "C_trend_pullback", "rule_direction": "long", "time_stop_sessions": 2,
                     "data_cutoff": at(11, 0).isoformat(), "inputs": []}

    def analysis(self, db):
        result = {"status": "ok", "output": LONG, "tool_calls": [], "error": None, "prompt_version": "p",
                  "playbook_version": "playbook-v1"}
        return ledger.save_analysis(db, pack=self.pack, fp="f", engine="fake-engine", started=at(11, 1),
                                    finished=at(11, 2), result=result)

    def test_private_file_wal_and_ai_off_by_default(self):
        with ledger.connect(self.path) as db:
            self.assertFalse(ledger.ai_enabled(db))
            self.assertEqual(db.execute("PRAGMA journal_mode").fetchone()[0], "wal")
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        with ledger.read_only(self.path.with_name("missing.sqlite3")) as db:
            self.assertIsNone(db)

    def test_ideas_are_immutable_and_never_before_their_cutoff(self):
        with ledger.connect(self.path) as db:
            analysis_id = self.analysis(db)
            with self.assertRaises(ValueError):
                ledger.record_idea(db, analysis_id, LONG, self.pack, "long", at(10, 59))
            ledger.record_idea(db, analysis_id, LONG, self.pack, "long", RECORDED)
        with ledger.connect(self.path) as db:
            for statement in ("UPDATE ideas SET direction='short'", "DELETE FROM ideas"):
                with self.assertRaisesRegex(sqlite3.IntegrityError, "immutable"):
                    db.execute(statement)

    def test_static_daily_is_computed_once_per_session(self):
        calls = []
        compute = lambda: calls.append(1) or {"atr14": {"value": 2.0}}
        with ledger.connect(self.path) as db:
            first, cached_first = ledger.static_daily(db, "AAA", "2026-12-04", compute, at(9, 21))
            second, cached_second = ledger.static_daily(db, "AAA", "2026-12-04", compute, at(11, 0))
        self.assertEqual((len(calls), cached_first, cached_second), (1, False, True))
        self.assertEqual(first, second)

    def test_grade_due_waits_for_the_window_then_records_once(self):
        bars = two_sessions(101, 106.5)
        bars[0] = bar(D1, 11, 5, 101, 106.2, 100.9, 106.0)
        def read_bars(symbol, since, as_of):
            return bars
        with ledger.connect(self.path) as db:
            analysis_id = self.analysis(db)
            ledger.record_idea(db, analysis_id, LONG, self.pack, "long", RECORDED)
            self.assertEqual(ledger.grade_due(db, read_bars, at(15, 30)), 0)  # Baseline still open.
            self.assertEqual(ledger.grade_due(db, read_bars, at(15, 30, D2)), 0)  # Close not received yet.
            self.assertEqual(ledger.grade_due(db, read_bars, AS_OF), 1)
            self.assertEqual(ledger.grade_due(db, read_bars, AS_OF), 0)
            self.assertEqual(db.execute("SELECT count(*) FROM outcomes").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM comparisons").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
