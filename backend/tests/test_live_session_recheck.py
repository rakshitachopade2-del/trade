"""Fictional cash prices for the local legacy-capture bridge."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta
import json
from pathlib import Path
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

from backend.app import live_scanner as live
from backend.app import live_session_recheck as bridge
from backend.app.kite_capture_data import INTERVAL
from backend.app.loader import IST


DAY = datetime(2026, 11, 30, 9, 15, tzinfo=IST)
PRIOR = DAY - timedelta(days=3)
END = DAY + INTERVAL * 20
SEEN = END + timedelta(seconds=5)
PUBLISHED = SEEN + timedelta(seconds=20)


def bars(opening, closes):
    return [((opening+i*INTERVAL).isoformat(), (opening+(i+1)*INTERVAL).isoformat(),
             p, p+1, p-1, p, 100) for i, p in enumerate(closes)]


class RecheckTests(unittest.TestCase):
    def setUp(self):
        self.folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(self.folder) / 'local.sqlite'
        self.symbols = {"CAS": 1, "NONCAS": 2, "NOGATE": 3, "EXDATE": 4, "GAP": 5}
        self.knowledge = {"trade_date": PRIOR.date().isoformat(), "members": {"CAS", "GAP", "EXDATE"},
                          "ineligible_members": {"NONCAS"}, "observed_at": PUBLISHED.isoformat(),
                          "source_url": "fixture:official-master", "source_sha256": "fixture"}
        live.save_membership(self.path, DAY.date(), DAY, self.symbols)
        self.raw = {"bar_end": live.timestamp(END), "as_of": live.timestamp(SEEN), "rule_version": bridge.LEGACY,
                    "session_date": DAY.date().isoformat(), "universe_observed_at": live.timestamp(DAY),
                    "previous_session": PRIOR.date().isoformat(),
                    "previous_session_evidence": {"session_date": PRIOR.date().isoformat(), "completed_bars": 75,
                                                  "first_start": PRIOR.isoformat(),
                                                  "last_end": PRIOR.replace(hour=15, minute=30).isoformat(),
                                                  "available_at": DAY.isoformat()},
                    "coverage": {s: "missing_previous_session" for s in self.symbols},
                    "corporate_actions": {"observed_at": DAY.isoformat(), "source": "fixture", "status": "checked",
                                          "symbols": ["EXDATE"]}}
        self.current = bars(DAY, [101.0]*18+[100.5, 100.0])
        with closing(live.open_store(self.path)) as db, db:
            for s, tok in self.symbols.items():
                series = bars(PRIOR, [104.0]*(75 if s=="NONCAS" else 72))
                series[0] = (*series[0][:4], 99, *series[0][5:])
                live.save_inputs(db, s, tok, live.timestamp(DAY), series)
                rows = self.current if s!="GAP" else self.current[1:]
                live.save_inputs(db, s, tok, live.timestamp(SEEN), rows)
            self.insert_scan(db, self.raw)
        self.clock = lambda: PUBLISHED
        self.proof = lambda prior, now: self.knowledge

    def insert_scan(self, db, raw):
        db.execute("INSERT INTO workspace_scans VALUES(?,?,?,?,?,?)",
                   (raw["as_of"], raw["bar_end"], json.dumps(raw), "[]",
                    json.dumps({s:100 for s in self.symbols}),
                    json.dumps({s:live.timestamp(SEEN) for s in self.symbols})))

    def run_check(self):
        return bridge.recheck(self.path, DAY.date(), clock=self.clock, evidence_reader=self.proof)

    def test_recheck_uses_dated_flags_and_visible_prices_and_publishes_once(self):
        with closing(live.open_store(self.path)) as db, db:
            # Later correction falls between original and new publication times.
            changed = [(*self.current[-1][:2], 200, 201, 199, 200, 100)]
            live.save_inputs(db, "CAS", 1, live.timestamp(SEEN+timedelta(seconds=5)), changed)
            n = db.execute("SELECT count(*) FROM scan_candle_versions").fetchone()[0]
        with patch("socket.create_connection", side_effect=AssertionError("unexpected external call")):
            result = self.run_check()
        self.assertEqual(result["rule_version"],live.RULE)
        self.assertEqual(result["replay_origin"]["source_as_of"], self.raw["as_of"])
        self.assertEqual(result["as_of"], live.timestamp(PUBLISHED))
        self.assertEqual(result["coverage"], {"CAS":"qualified", "NONCAS":"qualified",
                         "NOGATE":"missing_previous_session","EXDATE":"known_ex_date","GAP":"missing_current_bars"})
        self.assertEqual([r["symbol"] for r in result["ranked"]], ["CAS","NONCAS"])
        self.assertEqual(result["ranked"][0]["close"], 100)
        self.assertEqual(result["ranked"][0]["previous_levels_observed_at"], live.timestamp(PUBLISHED))
        self.assertEqual(result["ranked"][0]["available_at"], live.timestamp(PUBLISHED))
        self.assertIsNone(self.run_check())
        with closing(live.open_store(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM workspace_scans").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM scan_candle_versions").fetchone()[0], n)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM watch_events").fetchone()[0], 2)

    def test_waits_for_verified_master_and_skips_incomplete_capture_cycles(self):
        self.knowledge["observed_at"] = (PUBLISHED+INTERVAL).isoformat()
        self.assertIsNone(self.run_check())
        self.knowledge["observed_at"] = PUBLISHED.isoformat()
        with closing(live.open_store(self.path)) as db, db:
            self.raw["coverage"]["CAS"] = "cycle_deadline"
            db.execute("UPDATE workspace_scans SET payload=?", (json.dumps(self.raw),))
        self.assertIsNone(self.run_check())

    def test_timeout_and_late_republication_avoid_retroactive_alerts(self):
        self.clock = lambda: PUBLISHED + 6*INTERVAL
        result = self.run_check()
        self.assertEqual(result["qualified"], 2)
        self.assertEqual(live.live_state(result, self.clock())["state"], "stale")
        with closing(live.open_store(self.path)) as db:
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name='watch_events'").fetchone())

    def test_concurrent_recheck_publishes_one_scan_and_one_event_per_stock(self):
        readers = Barrier(2)
        def evidence(prior, now):
            readers.wait(timeout=5)
            return self.knowledge
        self.proof = evidence
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(self.run_check) for _ in range(2)]
            first, second = (f.result() for f in futures)
        self.assertEqual(first, second)
        with closing(live.open_store(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM workspace_scans").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM watch_events").fetchone()[0], 2)
