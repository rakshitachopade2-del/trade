"""Both-period freeze barrier and saved-result HTTP projection, with fictional input records."""

import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import main, methods_holdout, methods_trial
from backend.app.shortlist_test import blind_digest


class MethodsHoldoutTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch.object(main, "PRIVATE_DATA", self.root))
        self.records = {}
        for period, (start, end) in methods_holdout.PERIODS.items():
            (self.root / f"shortlist-{period}").mkdir()
            scans = [{"as_of": start.isoformat(), "picks": ["SYNTHETIC"]}]
            self.records[period] = {
                "period": period, "version": methods_holdout.VERSION, "evaluation_start": start.isoformat(),
                "evaluation_end": end.isoformat(), "availability": "Fictional test clock",
                "sources": ["Synthetic fixture"], "symbols": ["SYNTHETIC"], "price_basis_check": {},
                "archive_revision": "synthetic", "input_sha256": {"fixture": "synthetic"},
                "blind_sha256": blind_digest(scans), "protocol_sha256": "synthetic", "scans": scans,
            }
        self.enterContext(patch.object(methods_holdout, "prepare",
                                       side_effect=lambda directory, period: (self.records[period], {})))
        self.enterContext(patch.object(methods_holdout, "inputs_key", return_value={"fixture": "synthetic"}))
        self.scorer = self.enterContext(patch.object(
            methods_trial, "score_methods",
            return_value={"methods": {m: {} for m in methods_trial.METHODS},
                          "comparisons": {m: {} for m in methods_trial.COMPARISONS},
                          "outcomes": [{"sensitive": "fixture-row"}], "days": {"fixture": {}}},
        ))
        self.route = "/api/research/methods-tests"

    def path(self, period, filename):
        return self.root / f"shortlist-{period}" / filename

    def test_altered_second_period_prevents_first_outcome_read_or_publication(self):
        methods_holdout.run("freeze", self.root)
        path = self.path("march", methods_holdout.BLIND_FILE)
        saved = json.loads(path.read_bytes())
        saved["scans"] = []
        path.write_text(json.dumps(saved))
        with self.assertRaisesRegex(ValueError, "march"):
            methods_holdout.run("score", self.root)
        self.scorer.assert_not_called()
        self.assertTrue(all(not self.path(p, methods_holdout.REPORT_FILE).exists()
                            for p in methods_holdout.PERIODS))

    def test_read_only_endpoint_projects_only_saved_aggregates(self):
        with TestClient(main.app) as client:
            methods_holdout.run("freeze", self.root)
            self.assertEqual(client.get(self.route).json(), {"studies": [], "missing_periods": ["january", "march"]})
            self.scorer.assert_not_called()
            methods_holdout.run("score", self.root)
            self.assertEqual(self.scorer.call_count, 2)
            controls = [self.path(p, methods_holdout.REPORT_FILE) for p in methods_holdout.PERIODS]
            original = [path.read_bytes() for path in controls]
            before = client.get(self.route)
            self.assertEqual(before.status_code, 200)
            payload = before.json()
            self.assertEqual(payload["missing_periods"], [])
            self.assertEqual([r["period"] for r in payload["studies"]], ["january", "march"])
            for r in payload["studies"]:
                self.assertEqual(r["sources"], ["Synthetic fixture"])
                self.assertEqual(r["blind_sha256"], self.records[r["period"]]["blind_sha256"])
                self.assertTrue({"scans", "outcomes", "days", "input_sha256"}.isdisjoint(r))
            for method in ("post", "put", "delete"):
                self.assertEqual(getattr(client, method)(self.route).status_code, 405)
            self.assertEqual([path.read_bytes() for path in controls], original)
            controls[0].unlink()
            single = client.get(self.route).json()
            self.assertEqual(single["missing_periods"], ["january"])
            self.assertEqual(len(single["studies"]), 1)
            self.assertEqual(self.scorer.call_count, 2)

    def test_mismatched_identity_or_partial_method_collection_reports_503(self):
        methods_holdout.run("freeze", self.root)
        methods_holdout.run("score", self.root)
        path = self.path("january", methods_holdout.REPORT_FILE)
        valid = json.loads(path.read_bytes())
        with TestClient(main.app) as client:
            for key, value in [("period", "march"), ("version", "other"), ("methods", {"levels": {}})]:
                with self.subTest(field=key):
                    path.write_text(json.dumps({**valid, key: value}))
                    self.assertEqual(client.get(self.route).status_code, 503)
            self.assertEqual(self.scorer.call_count, 2)
