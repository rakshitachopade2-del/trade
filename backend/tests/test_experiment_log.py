"""Synthetic journal tests. No provider or persistent research files are used."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from backend.app import experiment_log as log


class ExperimentLogTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "synthetic #1" / "record.sqlite3"
        self.plan = {"mode": "synthetic", "rules": ["α", "β"]}

    def test_private_exclusive_creation_and_round_trip(self):
        head = log.create(self.path, self.plan)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            log.create(self.path, {"changed": True})
        end = log.append(self.path, "seal", {"status": "synthetic"}, expected_head=head)
        first, last = log.read(self.path, expected_head=end)
        self.assertEqual(set(first), {"seq", "key", "written_at", "payload", "digest"})
        self.assertEqual(first["payload"], self.plan)
        self.assertEqual((first["seq"], first["key"], first["digest"]), (1, "registration", head))
        self.assertEqual((last["seq"], last["key"], last["digest"]), (2, "seal", end))
        self.assertEqual(datetime.fromisoformat(first["written_at"]).utcoffset(), timedelta(hours=5, minutes=30))
        with self.assertRaisesRegex(ValueError, "sealed"):
            log.append(self.path, "late", {}, expected_head=end)

    def test_missing_files_and_bad_events_do_not_create_or_overwrite_data(self):
        with self.assertRaises(FileNotFoundError):
            log.read(self.path)
        with self.assertRaises(FileNotFoundError):
            log.append(self.path, "early", {}, expected_head="wrong")
        self.assertFalse(self.path.parent.exists())
        with self.assertRaises(ValueError):
            log.create(self.path, {"bad": float("nan")})
        self.assertFalse(self.path.exists())
        head = log.create(self.path, self.plan)
        for key, payload, expected in (("registration", {}, head), (" ", {}, head),
                                       ("day", [], head), ("day", {"bad": float("inf")}, head),
                                       ("day", {}, None), ("day", {}, "stale")):
            with self.assertRaises(ValueError):
                log.append(self.path, key, payload, expected_head=expected)
        self.assertEqual(len(log.read(self.path, expected_head=head)), 1)

    def test_concurrent_writers_cannot_extend_the_same_head_twice(self):
        head = log.create(self.path, self.plan)
        barrier = Barrier(2)

        def race(key):
            barrier.wait(timeout=5)
            try:
                return log.append(self.path, key, {}, expected_head=head)
            except ValueError as error:
                self.assertIn("head", str(error))
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            winners = [digest for digest in pool.map(race, ("demo-a", "demo-b")) if digest]
        self.assertEqual(len(winners), 1)
        self.assertEqual(len(log.read(self.path, expected_head=winners[0])), 2)

    def test_sql_guards_block_changes_replacements_and_gaps(self):
        head = log.create(self.path, self.plan)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA recursive_triggers=OFF")
            for query in ("UPDATE events SET payload='{}'", "DELETE FROM events",
                          "REPLACE INTO events VALUES(1,'different','','{}','')",
                          "REPLACE INTO events VALUES(2,'registration','','{}','')",
                          "INSERT INTO events VALUES(3,'gap','','{}','')"):
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(query)
        self.assertEqual(len(log.read(self.path, expected_head=head)), 1)

    def test_removed_schema_guard_prevents_reads_and_writes(self):
        head = log.create(self.path, self.plan)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DROP TRIGGER no_update")
        with self.assertRaisesRegex(ValueError, "schema"):
            log.read(self.path)
        with self.assertRaisesRegex(ValueError, "schema"):
            log.append(self.path, "day", {}, expected_head=head)

    def _alter_outside_store(self, trigger, statement):
        # Model a file edit that bypasses the normal SQL guards, then restores them.
        with closing(sqlite3.connect(self.path)) as db, db:
            sql, = db.execute("SELECT sql FROM sqlite_master WHERE name=?", (trigger,)).fetchone()
            db.execute("DROP TRIGGER " + trigger)
            db.execute(statement)
            db.execute(sql)

    def test_changed_history_is_rejected_before_appending_or_reading(self):
        first = log.create(self.path, self.plan)
        head = log.append(self.path, "day", {}, expected_head=first)
        self._alter_outside_store("no_update", "UPDATE events SET payload='{}' WHERE seq=1")
        with self.assertRaisesRegex(ValueError, "chain"):
            log.read(self.path)
        with self.assertRaisesRegex(ValueError, "chain"):
            log.append(self.path, "seal", {}, expected_head=head)

    def test_external_head_detects_truncation_to_otherwise_valid_prefix(self):
        first = log.create(self.path, self.plan)
        end = log.append(self.path, "seal", {}, expected_head=first)
        self._alter_outside_store("no_delete", "DELETE FROM events WHERE seq=2")
        self.assertEqual(len(log.read(self.path)), 1)
        with self.assertRaisesRegex(ValueError, "head"):
            log.read(self.path, expected_head=end)
