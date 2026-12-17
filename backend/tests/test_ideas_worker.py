import sqlite3
from contextlib import closing
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.ideas import agent, ledger, worker
from backend.app.main import app
from backend.tests.ideas_fixtures import at, daily_bars, intraday, outlier, scan

NOW = at(11, 3)
SPIKE = [129.5 + 0.2 * i for i in range(20)] + [134.0]  # +2.25 ATR by the 11:00 bar.


def short_idea(cutoff):
    return {"symbol": "AAA", "data_cutoff": cutoff, "setup": "A_no_news_fade", "verdict": "short",
            "entry": {"type": "on_confirmation", "zone": [133.5, 134.0], "trigger": "No new high for 3 bars."},
            "stop": 135.0, "targets": [131.0, 130.0], "reward_risk": 2.1, "expected_move_pct": [1.2, 2.0],
            "expected_time": "1-3 sessions", "time_stop": "close of day 3", "time_stop_sessions": 3,
            "confidence": "high", "reasons_for": ["Quiet news", "2.25 ATR", "Outside peers"],
            "reasons_against": ["Sector unknown", "Momentum"], "invalidated_if": "New high above 135.",
            "checks_run": [], "evidence_refs": []}


class WorkerTest(unittest.TestCase):
    def setUp(self):
        self.store = Path(self.enterContext(TemporaryDirectory())) / "ideas.sqlite3"
        self.scan = scan(at(11, 0), outliers=[outlier("AAA", 2.5)])
        self.readers = worker.Readers(
            scan=lambda now: self.scan, daily_bars=lambda symbols, day, observed: {"AAA": daily_bars()},
            intraday=lambda symbols, cutoff, observed: {"AAA": intraday(SPIKE)}, notices=lambda observed: [],
            exdates=lambda observed: {}, ban=lambda now: {"symbols": set(), "as_of": NOW.isoformat(), "source": "x"},
            bars_for=lambda symbol, since, as_of: [], wall=lambda: NOW)
        self.engine = agent.FakeEngine(short_idea(at(11, 0).isoformat()))

    def run_cycle(self, engine=None):
        return worker.run_cycle(NOW, engine=engine, store=self.store, readers=self.readers)

    def test_ai_is_off_by_default(self):
        summary = self.run_cycle(self.engine)
        self.assertEqual(summary["candidates"], [{"symbol": "AAA", "setup": "A_no_news_fade"}])
        self.assertEqual((summary["ai_calls"], summary["ideas"]), (0, 0))
        self.assertEqual(self.engine.requests, [])
        with ledger.connect(self.store) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM evidence").fetchone()[0], 1)
            run = db.execute("SELECT status, candidates FROM runs").fetchone()
        self.assertEqual(tuple(run), ("ok", 1))

    def test_enabled_cycle_records_one_idea_and_reuses_the_verdict(self):
        with ledger.connect(self.store) as db:
            ledger.set_ai_enabled(db, True, NOW)
        first = self.run_cycle(self.engine)
        self.assertEqual((first["ai_calls"], first["ideas"]), (1, 1))
        second = self.run_cycle(self.engine)
        self.assertEqual((second["ai_calls"], second["cache_skips"], second["ideas"]), (0, 1, 0))
        self.assertEqual(len(self.engine.requests), 1)
        # Price moving past the stop changes the fingerprint and re-runs the analysis.
        self.readers.intraday = lambda symbols, cutoff, observed: {"AAA": intraday(SPIKE[:-1] + [135.2])}
        self.assertEqual(self.run_cycle(self.engine)["ai_calls"], 1)
        with ledger.connect(self.store) as db:
            row = db.execute("SELECT direction, rule_direction, recorded_at, data_cutoff FROM ideas").fetchone()
            stored = db.execute("SELECT output FROM analyses").fetchone()[0]
        self.assertEqual(tuple(row), ("short", "short", NOW.isoformat(), at(11, 0).isoformat()))
        self.assertIn('"confidence": "medium"', stored)  # Capped: sector checks are unknown.

    def test_engine_reward_risk_claim_is_not_trusted(self):
        with ledger.connect(self.store) as db:
            ledger.set_ai_enabled(db, True, NOW)
        claim = {**short_idea(at(11, 0).isoformat()), "targets": [131.5, 130.0], "reward_risk": 2.1}  # Really 1.80.
        summary = self.run_cycle(agent.FakeEngine(claim))
        self.assertEqual((summary["ai_calls"], summary["ideas"]), (1, 0))

    def test_failed_scan_makes_no_candidates(self):
        self.scan["coverage"] = {"AAA": "cycle_deadline", "BBB": "price_request_failed", "CCC": "qualified"}
        summary = self.run_cycle(self.engine)
        self.assertEqual((summary["status"], summary["candidates"]), ("scanner_failed", []))

    def test_routes_read_the_store_and_hide_live_outcomes(self):
        with ledger.connect(self.store) as db:
            ledger.set_ai_enabled(db, True, NOW)
        self.run_cycle(self.engine)
        with patch.object(ledger, "STORE", self.store), patch("backend.app.ideas.routes.datetime") as clock:
            clock.now.return_value = NOW
            client = TestClient(app)
            today = client.get("/api/ideas").json()
            past = client.get("/api/ideas/ledger").json()
        self.assertTrue(today["ai_enabled"])
        self.assertEqual(today["ideas"][0]["symbol"], "AAA")
        self.assertNotIn("outcome", today["ideas"][0])
        self.assertEqual((past["ideas"][0]["status"], past["ideas"][0]["outcome"]), ("open", None))
        self.assertEqual(today["scorecard"]["warning"], "Too few graded ideas to judge")

    def test_routes_without_a_store(self):
        with patch.object(ledger, "STORE", self.store.with_name("absent.sqlite3")):
            body = TestClient(app).get("/api/ideas").json()
        self.assertEqual((body["ai_enabled"], body["ideas"]), (False, []))
        self.assertFalse(self.store.with_name("absent.sqlite3").exists())

    def test_ai_consent_is_off_until_switched_on_locally(self):
        with patch.object(ledger, "STORE", self.store):
            client = TestClient(app, base_url="http://127.0.0.1")
            self.assertEqual(client.post("/api/ideas/settings", json={"ai_enabled": "yes"}).status_code, 422)
            self.assertFalse(client.get("/api/ideas").json()["ai_enabled"])
            first = client.get("/api/ideas/settings").json()
            self.assertEqual((first["ai_enabled"], first["engine"], first["model"]), (False, "claude-code", None))
            self.assertEqual(client.post("/api/ideas/settings", json={"ai_enabled": True}).json()["ai_enabled"], True)
            self.assertTrue(client.get("/api/ideas").json()["ai_enabled"])
            with patch.object(agent, "codex_models", return_value=[("gpt-test", "GPT Test")]):
                chosen = client.post("/api/ideas/settings", json={"engine": "codex", "model": "gpt-test"}).json()
                self.assertEqual((chosen["engine"], chosen["model"], chosen["ai_enabled"]), ("codex", "gpt-test", True))
                self.assertEqual(client.post("/api/ideas/settings", json={"model": "claude-opus-5-5"}).status_code, 422)
            self.assertEqual(client.post("/api/ideas/settings", json={"engine": "other"}).status_code, 422)
            with ledger.read_only(self.store) as db:
                self.assertEqual(ledger.engine_choice(db), ("codex", "gpt-test"))
            remote = TestClient(app, base_url="http://desk.example")
            self.assertEqual(remote.post("/api/ideas/settings", json={"ai_enabled": False}).status_code, 403)

    def test_other_stores_are_opened_read_only(self):
        other = self.store.with_name("candles.sqlite")
        with closing(sqlite3.connect(other)) as db:
            db.execute("CREATE TABLE t (x)")
        with worker.read_db(other) as db, self.assertRaises(sqlite3.OperationalError):
            db.execute("INSERT INTO t VALUES (1)")


if __name__ == "__main__":
    unittest.main()
