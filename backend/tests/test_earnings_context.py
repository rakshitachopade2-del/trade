"""HTTP boundary for the offline earnings groups. No broker or private archive access."""

from datetime import datetime
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import earnings_reaction_store as store, earnings_runup
from backend.app.main import app


class EarningsContextTests(TestCase):
    def test_read_only_route_uses_server_time_and_local_archive(self):
        now = datetime.now(store.IST)
        demo = {"source": "SYNTHETIC", "groups": [], "paired": 0}
        with (TestClient(app) as client, patch.object(store, "datetime") as clock,
              patch.object(store, "database", return_value="synthetic-db"),
              patch.object(earnings_runup, "report", return_value=demo) as read):
            clock.now.return_value = now
            response = client.get("/api/workspace/earnings-context")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(response.json(), demo)
            self.assertEqual(client.post("/api/workspace/earnings-context").status_code, 405)
            read.assert_called_once_with(now, directory=store.INPUT_DIR, database="synthetic-db")

    def test_missing_or_unverifiable_archive_is_not_an_empty_study(self):
        with TestClient(app) as client, patch.object(earnings_runup, "report") as read:
            for failure in (FileNotFoundError("private-path"), ValueError("digest mismatch")):
                read.side_effect = failure
                response = client.get("/api/workspace/earnings-context")
                self.assertEqual(response.status_code, 503)
                self.assertNotIn(str(failure), response.text)
