import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app import workspace_alerts as alerts
from backend.app import workspace_tools
from backend.app.loader import IST


class AlertTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        alerts.create_tables(self.db)
        self.open = datetime(2026, 11, 30, 9, 15, tzinfo=IST)
        self.db.execute("INSERT INTO watch_levels VALUES (1,'TEST',100,'support',?)", (self.open.isoformat(),))

    def scan(self, minute, price, candidates=(), lag=5):
        bar = self.open + timedelta(minutes=minute)
        snap = {"as_of": (bar + timedelta(seconds=lag)).isoformat(), "bar_end": bar.isoformat()}
        alerts.process_scan(self.db, snap, candidates, {"TEST": price})

    def events(self):
        return self.db.execute("SELECT origin,price FROM watch_events ORDER BY bar_end").fetchall()

    def test_entry_crossing_rearm_and_retry(self):
        for minute, price in ((5, 104), (10, 99), (10, 99), (15, 100.1), (20, 102), (25, 100.25)):
            self.scan(minute, price)
        self.assertEqual(self.events(), [("manual", 99), ("manual", 100.25)])

    def test_no_signal_from_gaps_future_or_stale_candles(self):
        self.scan(-5, 100)
        self.scan(5, 102)
        self.scan(10, 100, lag=-1)
        self.scan(10, 100, lag=300)
        self.scan(20, 98)
        self.assertEqual(self.events(), [])

    def test_scanner_zone_persists_when_indicator_temporarily_drops(self):
        row = [{"symbol": "TEST", "direction": "resistance", "previous_high": 110, "previous_low": 100, "level": 110}]
        for minute, price, candidates in ((5, 109, row), (10, 108, []), (15, 109, row),
                                          (20, 106, []), (25, 108, row)):
            self.scan(minute, price, candidates)
        self.assertEqual(self.events(), [("scanner", 109), ("scanner", 108)])

    def test_scanner_launch_at_cutoff_does_not_open_terminal(self):
        app = FastAPI()
        app.include_router(workspace_tools.router)
        client = TestClient(app, base_url="http://127.0.0.1:8000")
        with patch.object(workspace_tools, "datetime") as clock, patch.object(workspace_tools.subprocess, "run") as run:
            clock.now.return_value = self.open.replace(hour=15, minute=30)
            response = client.post("/api/workspace/start-scanner")
        self.assertEqual(response.status_code, 409)
        self.assertIn("15:30 IST", response.json()["detail"])
        run.assert_not_called()

    def test_local_crud_and_origin(self):
        app = FastAPI()
        app.include_router(alerts.router)
        app.include_router(workspace_tools.router)
        client = TestClient(app, base_url="http://127.0.0.1:8000")
        with TemporaryDirectory() as directory, patch.object(alerts, "DATABASE", Path(directory) / "t.db"):
            body = {"symbol":" test ", "direction":"support", "price":12.5}
            url = "/api/workspace/levels"
            self.assertEqual(client.post(url, json=body, headers={"origin":"https://example.org"}).status_code, 403)
            self.assertEqual(client.post(url, json=body, headers={"host":"untrusted.example"}).status_code, 403)
            saved = client.post(url, json=body, headers={"origin":"http://127.0.0.1:8000"}).json()
            self.assertEqual(saved["symbol"], "TEST")
            self.assertEqual(client.post(url, json=body).json()["id"], saved["id"])
            self.assertEqual(len(client.get("/api/workspace/alerts").json()["levels"]), 1)
            self.assertEqual(client.delete(f"{url}/{saved['id']}").status_code, 204)
            self.assertEqual(client.get("/api/workspace/alerts").json()["levels"], [])
            for endpoint in ("explain-rule", "start-scanner"):
                self.assertEqual(client.post(f"/api/workspace/{endpoint}", headers={"sec-fetch-site":"cross-site"}).status_code, 403)

    def test_explanation_requires_subscription_and_reuses_answer(self):
        with patch.object(workspace_tools, "find_codex", return_value="/codex"), \
             patch.object(workspace_tools.subprocess, "run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout, run.return_value.stderr = "", "Logged in using an API key"
            with self.assertRaises(workspace_tools.HTTPException) as blocked:
                workspace_tools.explain_with_subscription()
            self.assertEqual(blocked.exception.status_code, 409)
            self.assertEqual(run.call_count, 1)
        with patch.object(workspace_tools, "cached_explanation", ""), \
             patch.object(workspace_tools, "explain_with_subscription", return_value="Example") as ask:
            self.assertEqual(workspace_tools.explain_rule(), workspace_tools.explain_rule())
            ask.assert_called_once()
