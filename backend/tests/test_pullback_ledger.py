"""Fictional replay records only. No private or market data is read."""

from dataclasses import replace
from datetime import datetime, time, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from backend.app import experiment_log as log, pullback_demo as demo, pullback_ledger as store
from backend.app.loader import IST
from backend.app.pullback_ledger import Ledger


DAY = demo.FIRST
REGISTRATION = datetime.combine(DAY - timedelta(days=1), time(8), IST)
SCORE = datetime.combine(DAY, time(10, 6), IST)
DEADLINE = SCORE + timedelta(minutes=4)


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "fictional.sqlite3"

    def create(self, **kwargs):
        return Ledger.create(self.path, demo.SESSIONS, registered_at=REGISTRATION, **kwargs)

    def test_registration_pins_full_protocol_calendar_and_source(self):
        with self.assertRaises(ValueError):
            Ledger.create(self.path, demo.SESSIONS[:-1], registered_at=REGISTRATION)
        with self.assertRaises(ValueError):
            Ledger.create(self.path, demo.SESSIONS, registered_at=SCORE)
        self.assertFalse(self.path.exists())
        book = self.create()
        with self.assertRaises(FileExistsError):
            self.create()
        with patch.object(store.study, "MIN_COMPLETE", 1):
            with self.assertRaisesRegex(ValueError, "protocol"):
                Ledger.load(self.path)
            with self.assertRaisesRegex(ValueError, "protocol"):
                book.select(demo._snapshot(DAY, 2))
        with self.assertRaisesRegex(ValueError, "synthetic"):
            book.select(replace(demo._snapshot(DAY, 2), actions_source="unexpected feed"))
        self.assertEqual(len(log.read(self.path, expected_head=book.head)), 1)
        saved = log.read(self.path)[0]
        self.assertEqual(saved["payload"]["mode"], "synthetic")
        self.assertEqual(saved["payload"]["registered_at"], REGISTRATION.isoformat())
        self.assertIn("sector_pullback.py", saved["payload"]["protocol"]["sources"])

    def test_stages_resume_and_conflicting_review_or_duplicate_day_fails(self):
        book = self.create()
        stale = Ledger.load(self.path)
        first, third = demo._snapshot(DAY, 2), demo._snapshot(DAY, 3)
        with self.assertRaises(ValueError):
            book.confirm(third)
        with self.assertRaises(ValueError):
            book.select(demo._snapshot(demo.SESSIONS[1], 2))
        book.select(first)
        with self.assertRaisesRegex(ValueError, "head"):
            stale.select(first)
        self.assertEqual(stale.next_action, "select")
        book = Ledger.load(self.path)
        self.assertEqual(book.next_action, "confirm")
        self.assertIsNone(book.report)
        with self.assertRaises(ValueError):
            book.select(first)
        with self.assertRaises(ValueError):
            book.confirm(replace(third, stocks=third.stocks[1:]))
        book.confirm(third)
        with self.assertRaises(ValueError):
            book.seal(as_of=SCORE)
        with self.assertRaises(ValueError):
            book.miss("outage", as_of=DEADLINE)
        recovered = Ledger.load(self.path)
        bars = tuple(demo._outcomes(DAY, -1))
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            recovered.score(bars[:-1], as_of=SCORE)
        with self.assertRaises(ValueError):
            recovered.score(bars, as_of=SCORE - timedelta(minutes=2))
        self.assertEqual(len(log.read(self.path)), 3)
        recovered.score(bars, as_of=SCORE)
        with self.assertRaises(ValueError):
            recovered.score(bars, as_of=SCORE)
        with self.assertRaises(ValueError):
            recovered.select(first)
        self.assertEqual(Ledger.load(self.path).scores, recovered.scores)
        self.assertIsNone(Ledger.load(self.path).report)

    def test_pending_cannot_be_sealed_and_missing_days_are_permanent(self):
        book = self.create()
        book.select(demo._snapshot(DAY, 2))
        book.confirm(demo._snapshot(DAY, 3))
        book.score([], as_of=DEADLINE)
        self.assertEqual(book.scores[0].status, "missing")
        for day in demo.SESSIONS[1:]:
            deadline = datetime.combine(day, time(10, 10), IST)
            with self.assertRaises(ValueError):
                book.miss("outage", as_of=deadline - timedelta(seconds=1))
            book.miss("outage", as_of=deadline)
        book.seal(as_of=deadline)
        verified = Ledger.load(self.path, expected_head=book.head)
        self.assertEqual(verified.report["status"], "inconclusive")
        self.assertEqual(verified.report["complete"], 0)
        self.assertEqual(len(verified.report["unavailable"]), 60)
        self.assertEqual(verified.report["unavailable"][0]["reason"], "incomplete")
        with self.assertRaises(ValueError):
            verified.seal(as_of=deadline)
        receipt = store.receipt_path(self.path)
        self.assertEqual(receipt.stat().st_mode & 0o777, 0o600)
        receipt.write_text("{}")
        with self.assertRaisesRegex(ValueError, "receipt"):
            Ledger.load(self.path)
        receipt.unlink()
        with self.assertRaisesRegex(ValueError, "receipt"):
            Ledger.load(self.path)

    def test_correct_hash_does_not_allow_a_changed_selection_or_timestamp(self):
        book = self.create()
        book.select(demo._snapshot(DAY, 2))
        registration, first = log.read(self.path)
        for i, changes in enumerate((dict(picks=[]), dict(as_of=REGISTRATION.isoformat()))):
            path = self.path.with_name(f"modified-{i}.sqlite3")
            head = log.create(path, registration["payload"])
            log.append(path, first["key"], {**first["payload"], **changes}, expected_head=head)
            with self.assertRaises(ValueError):
                Ledger.load(path)

    def test_interrupted_demo_replays_exactly_and_sealed_rerun_writes_nothing(self):
        book = self.create(exercise=store.DEMO_CASE)
        book.select(demo._snapshot(DAY, 2))
        book.confirm(demo._snapshot(DAY, 3))
        with self.assertRaisesRegex(ValueError, "registered synthetic"):
            book.score(demo._outcomes(DAY, 12), as_of=SCORE)
        resumed = store.run_demo(self.path)
        self.assertEqual(resumed.report["status"], "inconclusive")
        self.assertEqual((resumed.count, resumed.index, resumed.next_action), (182, 60, "sealed"))
        before = self.path.read_bytes()
        self.assertEqual(store.run_demo(self.path).head, resumed.head)
        self.assertEqual(self.path.read_bytes(), before)
        with self.assertRaisesRegex(ValueError, "head"):
            Ledger.load(self.path, expected_head=book.head)
        direct = demo.run(next(moves for label, moves, _ in demo.SCENARIOS if label == store.DEMO_CASE))
        self.assertEqual(resumed.report, direct)

    def test_receipt_detects_a_restore_of_an_earlier_valid_file(self):
        book = self.create()
        prefix = self.path.read_bytes()
        for day in demo.SESSIONS:
            book.miss("outage", as_of=datetime.combine(day, time(10, 10), IST))
        book.seal(as_of=book.as_of)
        self.path.write_bytes(prefix)
        with self.assertRaisesRegex(ValueError, "receipt"):
            Ledger.load(self.path)
