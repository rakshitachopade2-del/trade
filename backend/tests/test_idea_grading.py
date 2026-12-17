"""Point-in-time checks with synthetic five-minute prices and isolated fictional records."""

import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.app.ideas import ledger, routes, worker
from backend.tests.ideas_fixtures import at, intraday

FRIDAY = date(2026, 12, 4)
MONDAY = date(2026, 12, 7)
RECORDED = at(15, 7, FRIDAY)
AS_OF = at(15, 31, MONDAY)
LONG = dict(verdict="long", entry={"zone": [100, 101]}, stop=98, targets=[106], time_stop_sessions=2)
SHORT = dict(LONG, verdict="short", stop=103, targets=[95])


def two_days(price=101):
    return intraday([price] * 72, FRIDAY)[-1:] + intraday([price] * 75, MONDAY)


def both_directions(*bars):
    """Reflect the fictional prices about the midpoint of the entry zone."""
    yield LONG, bars
    yield SHORT, [dict(bar, open=201 - bar["open"], high=201 - bar["low"],
                       low=201 - bar["high"], close=201 - bar["close"]) for bar in bars]


class ExecutionTests(unittest.TestCase):
    def test_gap_through_stop_after_entry_loses_more_than_one_r(self):
        first, second = two_days()[:2]
        gap = dict(second, open=95, high=97, low=94, close=96)
        for idea, bars in both_directions(first, gap):
            with self.subTest(direction=idea["verdict"]):
                self.assertIsNone(ledger.grade(idea, bars, RECORDED, as_of=at(9, 20, MONDAY)))
                result = ledger.grade(idea, bars, RECORDED, as_of=AS_OF)
                self.assertEqual(result["exit_reason"], "stop")
                self.assertEqual(result["exit_price"], bars[1]["open"])
                self.assertEqual(result["r_multiple"], -2)

    def test_target_touched_possibly_before_fill_needs_another_touch_after_entry(self):
        first, second = two_days()[:2]
        ambiguous = dict(first, open=104, high=107, low=100, close=102)
        later = dict(second, open=102, high=107, low=101, close=102)
        for idea, bars in both_directions(ambiguous, later):
            with self.subTest(direction=idea["verdict"]):
                self.assertIsNone(ledger.grade(idea, bars[:1], RECORDED, as_of=AS_OF))
                result = ledger.grade(idea, bars, RECORDED, as_of=AS_OF)
                self.assertEqual(result["exit_reason"], "target")
                self.assertEqual(result["filled_at"], first["bar_end"])
                self.assertEqual(result["exit_at"], second["bar_end"])

    def test_close_confirms_target_after_entry_but_stop_still_takes_priority(self):
        first = dict(two_days()[0], open=104, high=107, low=100, close=106)
        for idea, bars in both_directions(first, dict(first, low=97)):
            with self.subTest(direction=idea["verdict"]):
                target = ledger.grade(idea, bars[:1], RECORDED, as_of=AS_OF)
                self.assertEqual((target["exit_reason"], target["exit_price"]), ("target", idea["targets"][0]))
                stop = ledger.grade(idea, bars[1:], RECORDED, as_of=AS_OF)
                self.assertEqual((stop["exit_reason"], stop["exit_price"]), ("stop", idea["stop"]))


class WindowTests(unittest.TestCase):
    def pending(self, bars, as_of=AS_OF):
        self.assertIsNone(ledger.baseline("long", bars, RECORDED, 2, as_of=as_of))
        self.assertIsNone(ledger.grade(LONG, bars, RECORDED, as_of=as_of))

    def test_final_session_open_early_close_and_late_receipt_all_wait(self):
        bars = two_days()
        received = datetime.fromisoformat(bars[-1]["available_at"])
        for cutoff in (at(9, 21, MONDAY), at(15, 16, MONDAY), at(15, 30, MONDAY),
                       received - timedelta(microseconds=1)):
            self.pending(bars, as_of=cutoff)
        actual = ledger.grade(LONG, bars, RECORDED, as_of=received)
        self.assertEqual(actual["exit_at"], at(15, 30, MONDAY).isoformat())
        self.assertEqual(actual["exit_reason"], "time")

    def test_filled_flat_costs_money_unfilled_and_no_trade_do_not(self):
        costs = ("net_5bp_pct", "net_10bp_pct")
        flat = ledger.grade(LONG, two_days(), RECORDED, as_of=AS_OF)
        self.assertEqual(tuple(flat[k] for k in costs), (-0.05, -0.10))
        unfilled = ledger.grade(LONG, two_days(price=104), RECORDED, as_of=AS_OF)
        self.assertEqual(unfilled["exit_reason"], "not_filled")
        for row in (unfilled, ledger.NO_TRADE):
            self.assertEqual(tuple(row[k] for k in costs), (0.0, 0.0))

    def test_missing_candle_or_session_cannot_be_replaced_with_a_later_one(self):
        bars = two_days()
        self.pending(bars[:12] + bars[13:])
        tuesday = date(2026, 12, 8)
        self.pending(bars[:1] + intraday([101] * 75, tuesday), as_of=at(15, 31, tuesday))
        self.pending(bars[1:])

    def test_invalid_ohlcv_unobserved_or_conflicting_prices_do_not_count(self):
        bars = two_days()
        for correction in (dict(close=0), dict(high=100), dict(open=float("inf")), dict(volume=0),
                           dict(bar_end=bars[-2]["bar_end"]), dict(available_at=bars[-1]["bar_start"])):
            self.pending([*bars[:-1], {**bars[-1], **correction}])
        self.pending([*bars[:-1], {k: v for k, v in bars[-1].items() if k != "available_at"}])
        conflict = dict(bars[-1], close=105, high=106)
        self.pending([conflict, *bars])
        self.pending([*bars, conflict])

    def test_early_target_and_later_revision_are_cut_off_at_receipt(self):
        first = two_days()[0]
        updated = dict(first, close=106, high=107, available_at=at(15, 16).isoformat())
        for bars in ([first, updated], [updated, first]):
            self.pending(bars, as_of=at(15, 15) + timedelta(seconds=59))
            result = ledger.grade(LONG, bars, RECORDED, as_of=at(15, 16))
            self.assertEqual(result["exit_reason"], "target")

    def test_holiday_is_skipped_and_unknown_calendar_is_ungraded(self):
        thursday, monday = date(2026, 12, 24), date(2026, 12, 28)
        bars = intraday([101] * 75, thursday)[-1:] + intraday([103] * 75, monday)
        result = ledger.baseline("short", bars, at(15, 22, thursday), 2, as_of=at(15, 31, monday))
        self.assertAlmostEqual(result["gross_pct"], -200 / 101)
        with patch.object(ledger, "trading_day", return_value=None):
            self.pending(two_days())
        with self.assertRaises(ValueError):
            self.pending(two_days(), as_of=AS_OF.replace(tzinfo=None))

    def test_worker_passes_the_requested_cutoff_and_keeps_receipts(self):
        first = two_days()[0]
        with patch.object(worker, "candle_rows", return_value={"FAKE": [tuple(first.values())]}) as read:
            self.assertEqual(worker.bars_for("FAKE", RECORDED, AS_OF), [first])
            read.assert_called_once_with(["FAKE"], RECORDED, AS_OF, AS_OF)


class ScorecardTests(unittest.TestCase):
    def test_multiple_analyses_and_late_rechecks_count_once_per_stock_setup_session(self):
        path = Path(self.enterContext(TemporaryDirectory())) / "fictional.sqlite3"
        with ledger.connect(path) as db:
            def record(setup, *, actionable=False):
                pack = dict(symbol="TEST", data_cutoff=at(15, 5).isoformat(), setup=setup,
                            rule_direction="long", time_stop_sessions=2)
                result = dict(status="ok", output=LONG if actionable else {"verdict": "no_trade"},
                              prompt_version="test", playbook_version="test", error=None, tool_calls=[])
                key = ledger.save_analysis(db, pack=pack, fp="synthetic", engine="fake", started=at(15, 6),
                                           finished=RECORDED, result=result)
                if actionable:
                    ledger.record_idea(db, key, LONG, pack, "long", RECORDED)
                return key

            idea = record("pullback", actionable=True)
            record("pullback")
            record("reversal")
            latest = record("reversal")
            self.assertEqual(ledger.grade_due(db, lambda *_: two_days(), AS_OF), 2)
            record("pullback")
            record("reversal")
            self.assertEqual(ledger.grade_due(db, lambda *_: self.fail("already graded"), AS_OF), 0)
            self.assertEqual({r[0] for r in db.execute("SELECT analysis_id FROM comparisons")}, {idea, latest})
            self.assertEqual(db.execute("SELECT COUNT(*) FROM outcomes").fetchone()[0], 1)

    def test_historical_record_is_readable_but_excluded_from_v2_comparison(self):
        path = Path(self.enterContext(TemporaryDirectory())) / "fictional.sqlite3"
        with ledger.connect(path) as db:
            for symbol in ("OLD", "NEW"):
                pack = dict(symbol=symbol, data_cutoff=at(15, 5).isoformat(), setup="test",
                            rule_direction="long", time_stop_sessions=2)
                result = dict(status="ok", output=LONG, prompt_version="test", playbook_version="test",
                              error=None, tool_calls=[])
                key = ledger.save_analysis(db, pack=pack, fp="synthetic", engine="fake", started=at(15, 6),
                                           finished=RECORDED, result=result)
                ledger.record_idea(db, key, LONG, pack, "long", RECORDED)
            with patch.object(ledger, "GRADING_VERSION", "ideas-grading-v1"):
                self.assertEqual(ledger.grade_due(db, lambda s, *_: two_days() if s == "OLD" else [], AS_OF), 1)
            self.assertEqual(ledger.grade_due(db, lambda *_: two_days(), AS_OF), 1)
            self.assertEqual(ledger.grade_due(db, lambda *_: two_days(), AS_OF), 0)
        with patch.object(ledger, "STORE", path):
            view = routes.ideas_ledger(10)
        self.assertEqual({r["symbol"]: r["grading_version"] for r in view["ideas"]},
                         {"OLD": "ideas-grading-v1", "NEW": "ideas-grading-v2"})
        self.assertEqual(view["scorecard"]["grading_version"], "ideas-grading-v2")
        self.assertEqual(view["scorecard"]["ideas"], 1)
        self.assertEqual(view["scorecard"]["comparison"]["count"], 1)
