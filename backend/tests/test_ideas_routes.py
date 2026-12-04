import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.ideas import ledger, routes
from backend.app.main import app
from backend.tests.ideas_fixtures import at
from backend.tests.test_ideas_worker import NOW, WorkerTest


class IdeasViewTest(unittest.TestCase):
    """The tab's read model: counts, freshness, source links and the activity job. Fictional fixtures."""

    setUp = WorkerTest.setUp
    run_cycle = WorkerTest.run_cycle

    def read(self, when=NOW):
        with patch.object(ledger, "STORE", self.store), patch("backend.app.ideas.routes.datetime") as clock:
            clock.now.return_value = when
            return TestClient(app).get("/api/ideas").json()

    def test_counts_freshness_and_links_for_a_recorded_idea(self):
        with ledger.connect(self.store) as db:
            ledger.set_ai_enabled(db, True, NOW)
        self.scan["ranked"] = []
        self.run_cycle(self.engine)
        self.run_cycle(self.engine)  # Second cycle reuses the cached verdict.
        body = self.read()
        self.assertEqual(body["today"], {"candidates": 1, "analysed": 1, "reused": 1, "ideas": 1})
        self.assertEqual(body["engine"], "claude-code")
        self.assertIn(body["freshness"]["state"], {"fresh", "stale"})
        self.assertEqual(body["freshness"]["data_cutoff"], at(11, 0).isoformat())
        self.assertIsInstance(body["analyses"][0]["sources"], list)

    def test_failed_scan_reads_as_failed_with_its_reason(self):
        self.scan["coverage"] = {"AAA": "cycle_deadline", "BBB": "price_request_failed", "CCC": "qualified"}
        self.run_cycle(self.engine)
        body = self.read()
        self.assertEqual(body["freshness"]["state"], "failed")
        self.assertIn("Scanner failed", body["freshness"]["reason"])
        with ledger.read_only(self.store) as db:
            job = routes.activity_status(NOW, db)
        self.assertEqual((job["state"], job["message"][:14]), ("error", "Scanner failed"))

    def test_activity_job_states(self):
        with ledger.read_only(self.store) as db:
            self.assertIsNone(db)
        self.assertEqual(routes.activity_status(NOW, _Empty()), {
            "state": "unknown", "message": "Trade ideas has no recorded cycle yet.", "started_at": None,
            "last_published_at": None, "next_at": None})
        with ledger.connect(self.store) as db:
            run = ledger.start_run(db, at(11, 1))
            self.assertEqual(routes.activity_status(NOW, db)["state"], "running")
            ledger.finish_run(db, run, at(11, 2), status="ok", candidates=2, ai_calls=1)
            self.assertIn("2 candidates, 1 analysed", routes.activity_status(NOW, db)["message"])
            self.assertEqual(routes.activity_status(at(11, 0, NOW.date().replace(day=7)), db)["state"], "stale")

    def test_links_keep_only_web_sources(self):
        pack = {"results": {"value": {"title": "Q2 results", "url": "https://nse.example/q2.pdf"}, "source": "NSE",
                            "as_of": "t"},
                "news": {"value": {"item": {"title": "Item", "url": "javascript:alert(1)"}}, "source": "x", "as_of": "t"},
                "fo_ban": {"value": False, "source": "https://nse.example/fo_secban.csv", "as_of": "t"}}
        self.assertEqual([l["url"] for l in routes.links(pack)],
                         ["https://nse.example/q2.pdf", "https://nse.example/fo_secban.csv"])


class _Empty:
    """A store with no runs table rows."""

    def execute(self, *args):
        return self

    def fetchone(self):
        return None


if __name__ == "__main__":
    unittest.main()
