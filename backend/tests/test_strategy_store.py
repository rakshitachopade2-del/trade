"""Database and HTTP contract tests with a labelled fictional experiment."""

import hashlib
import csv
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import strategy_store as store
from backend.app.main import app


SCAN = "2025-10-13T11:01:00+05:30"
FICTIONAL = "Synthetic strategy store test fixture"


class StrategyStoreTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.root / "store" / "experiments.sqlite3"
        self.enterContext(patch.object(store, "DATABASE", self.path))
        self.client = self.enterContext(TestClient(app))
        self.revisions = {"october": "a", "november": "b"}
        self.enterContext(patch("backend.app.strategy_trial.trial_fingerprint", side_effect=self.fingerprint))
        self.build = self.enterContext(patch("backend.app.strategy_trial.build_strategy_trial", side_effect=self.fixture))

    def fingerprint(self, directory, cohort):
        return hashlib.sha256((cohort + self.revisions[cohort]).encode()).hexdigest()

    def fixture(self, directory, cohort):
        fingerprint = self.fingerprint(directory, cohort)
        as_of = SCAN if cohort == "october" else SCAN.replace("-10-", "-11-")
        candidate = {"symbol": "TEST", "source": FICTIONAL, "last_available_at": as_of}
        return {"cohort": cohort, "fingerprint": fingerprint, "sources": [FICTIONAL],
                "archive_revision": self.revisions[cohort], "availability": FICTIONAL,
                "protocol": {"version": "synthetic-hourly"},
                "input_sha256": {"synthetic": fingerprint}, "rule_versions": {"levels": "v1", "overreaction": "v1"},
                "evaluation_start": as_of[:10], "evaluation_end": as_of[:10],
                "summary": {"levels": {"signals": 1}, "overreaction": {"signals": 0}},
                "paired_summary": {"paired_signals": 0, "mean_signed_move_pct": {"levels": None, "overreaction": None}},
                "scans": [{"as_of": as_of, "bar_end": as_of.replace("11:01", "11:00"),
                           "coverage": {"TEST": "qualified"}, "ranked": {"levels": [candidate], "overreaction": []},
                           "charts": {"TEST": []}, "outliers": [{"symbol": "TEST", "excess_pp": 1.2}]}],
                "outcomes": [{"as_of": as_of, "window_start": as_of.replace("11:01", "11:05"),
                              "window_end": as_of.replace("11:01", "11:35"),
                              "levels": {"symbol": "TEST", "level_visited": True, "signed_move_pct": 1.0},
                              "overreaction": None}]}

    def build_both(self):
        return store.refresh_archives(self.root, self.path)

    def test_outlier_chart_requires_original_inputs_and_obeys_frozen_cutoff(self):
        self.enterContext(patch.object(store, "PRIVATE_DATA", self.root))
        directory = self.root / "chart-pilot"
        directory.mkdir()
        observed = datetime.fromisoformat(SCAN)
        opening = observed.replace(hour=9, minute=15)
        prior = opening - timedelta(days=3)
        (directory / "membership_sessions.csv").write_text("date,kind\n2025-10-10,regular\n2025-10-13,regular\n")
        (directory / "membership_ex_dates.csv").write_text("symbol,date,known_on,source\n")
        (directory / "membership.csv").write_text(
            "symbol,status,effective_from,effective_to,available_at,source\n"
            f"TEST,eligible,{prior.isoformat()},,{prior.isoformat()},{FICTIONAL}\n")
        (directory / "market_provenance.json").write_text('{"source":"Synthetic strategy store test"}')

        def write_bars(late=False):
            with (directory / "market_bars.csv").open("w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["symbol", "bar_start", "bar_end", "available_at", "open", "high", "low", "close", "volume", "source"])
                for day, count in ((prior, 75), (opening, 22)):
                    for i in range(count):
                        start = day + timedelta(minutes=5*i)
                        end = start + timedelta(minutes=5)
                        receipt = end + timedelta(minutes=1)
                        if late and receipt == observed:
                            receipt += timedelta(minutes=5)
                        price = 999 if start >= observed - timedelta(minutes=1) else 100
                        writer.writerow(["TEST", start, end, receipt, price, price+1, price-1, price, 1, FICTIONAL])

        def reports(path, cohort):
            report = self.fixture(path, cohort)
            if cohort == "october":
                report["input_sha256"] = dict(store.archive_hashes(directory))
            return report

        self.build.side_effect = reports
        write_bars()
        first = self.build_both()["october"]["fingerprint"]
        params = {"as_of": SCAN, "symbol": "TEST", "run_id": first}
        url = "/api/strategies/october/outlier-chart"
        chart = self.client.get(url, params=params).json()
        self.assertEqual(chart["fingerprint"], first)
        self.assertEqual((chart["level"], chart["direction"], chart["previous_session"]), (101, "resistance", "2025-10-10"))
        self.assertEqual(len(chart["bars"]), 21)
        self.assertTrue(all(b["bar_end"] <= chart["bar_end"] and b["available_at"] <= SCAN and b["high"] == 101
                            for b in chart["bars"]))
        self.assertTrue(all(row["available_at"] is None or row["available_at"] <= SCAN for row in chart["timeframes"]))
        self.assertNotIn("summary", chart)
        self.assertEqual(self.client.get(url, params={**params, "symbol": "OTHER"}).status_code, 404)
        self.assertEqual(self.client.get(url, params={**params, "run_id": "wrong"}).status_code, 404)
        write_bars(late=True)
        self.assertEqual(self.client.get(url, params=params).status_code, 503)
        self.revisions["october"] = "revised"
        updated = self.build_both()["october"]["fingerprint"]
        self.assertEqual(self.client.get(url, params={**params, "run_id": updated}).status_code, 503)

    def test_catalogue_blind_and_explicit_reveal_reads(self):
        empty = self.client.get("/api/strategies").json()
        self.assertEqual(empty, {"cohorts": [], "missing_cohorts": ["october", "november"]})
        self.assertFalse(self.path.exists())
        record = self.build_both()["october"]
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.build.call_count, 2)
        catalog = self.client.get("/api/strategies").json()
        self.assertEqual([c["cohort"] for c in catalog["cohorts"]], ["october", "november"])
        self.assertEqual(catalog["cohorts"][0]["as_of_times"], [SCAN])
        self.assertEqual(catalog["cohorts"][0]["signal_times"], {"levels": [SCAN], "overreaction": []})
        self.assertEqual(catalog["cohorts"][0]["outlier_times"], [SCAN])
        self.assertEqual(catalog["cohorts"][0]["versions"][0]["fingerprint"], record["fingerprint"])
        self.assertEqual(catalog["cohorts"][0]["versions"][0]["protocol_version"], "synthetic-hourly")
        self.assertEqual(catalog["cohorts"][0]["versions"][0]["cadence"], "hourly")
        self.assertNotIn("summary", catalog["cohorts"][0])
        self.assertNotIn("paired_summary", catalog["cohorts"][0])
        params = {"as_of": datetime.fromisoformat(SCAN).astimezone(timezone.utc).isoformat(),
                  "run_id": record["fingerprint"]}
        blind = self.client.get("/api/strategies/october/scan", params=params).json()
        self.assertEqual(blind["ranked"]["levels"][0]["source"], FICTIONAL)
        self.assertEqual(blind["charts"], {"TEST": []})
        self.assertEqual(blind["outliers"][0]["symbol"], "TEST")
        self.assertFalse({"outcomes", "window_end", "summary", "paired_summary", "levels"} & blind.keys())
        revealed = self.client.get("/api/strategies/october/reveal", params=params).json()
        self.assertTrue(revealed["levels"]["level_visited"])
        self.assertIsNone(revealed["overreaction"])
        summary = self.client.get("/api/strategies/october/summary", params={"run_id": record["fingerprint"]}).json()
        self.assertEqual(summary["summary"]["levels"]["signals"], 1)
        self.assertEqual(summary["paired_summary"]["paired_signals"], 0)
        self.assertEqual(self.build.call_count, 2)

    def test_reuse_revisions_and_pinned_replay(self):
        original = self.build_both()
        catalog = self.client.get("/api/strategies").json()
        self.assertTrue(all(v["state"] == "reused" for v in self.build_both().values()))
        self.assertEqual(self.build.call_count, 2)
        self.assertEqual(self.client.get("/api/strategies").json(), catalog)
        self.revisions["october"] = "c"
        updated = self.build_both()
        self.assertEqual(self.build.call_count, 3)
        self.assertEqual(updated["november"]["fingerprint"], original["november"]["fingerprint"])
        old = original["october"]["fingerprint"]
        self.assertEqual(self.client.get("/api/strategies/october/summary").json()["archive_revision"], "c")
        self.assertEqual(self.client.get("/api/strategies/october/summary", params={"run_id": old}).json()["archive_revision"], "a")
        self.revisions["october"] = "a"
        self.assertEqual(self.build_both()["october"]["state"], "reused")
        restored = self.client.get("/api/strategies").json()["cohorts"][0]
        self.assertEqual(restored["fingerprint"], old)
        self.assertCountEqual([v["fingerprint"] for v in restored["versions"]],
                              [old, updated["october"]["fingerprint"]])

    def test_concurrent_writers_reuse_and_failed_batch_is_atomic(self):
        with ThreadPoolExecutor(2) as pool:
            futures = [pool.submit(self.build_both) for _ in range(2)]
            states = [f.result()["october"]["state"] for f in futures]
        self.assertCountEqual(states, ["built", "reused"])
        self.assertEqual(self.build.call_count, 2)
        before = self.client.get("/api/strategies").json()
        self.revisions = {"october": "c", "november": "d"}

        def incomplete(directory, cohort):
            report = self.fixture(directory, cohort)
            if cohort == "november":
                report["outcomes"].clear()
            return report

        self.build.side_effect = incomplete
        with self.assertRaisesRegex(ValueError, "outcome records"):
            self.build_both()
        self.assertEqual(self.client.get("/api/strategies").json(), before)
        self.assertEqual(self.client.get("/api/strategies/october/summary",
                                         params={"run_id": self.fingerprint(self.root, "october")}).status_code, 404)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM experiments").fetchone()[0], 2)

    def test_invalid_or_missing_inputs_never_fall_back_to_other_runs(self):
        self.assertEqual(self.client.get("/api/strategies/october/summary").status_code, 404)
        self.build_both()
        for suffix, params, status in (
            ("unknown/summary", {}, 404),
            ("october/scan", {"as_of": "2025-10-13T11:01:00"}, 422),
            ("october/scan", {"as_of": SCAN, "run_id": "obsolete"}, 404),
            ("october/reveal", {"as_of": SCAN.replace("11:01", "11:02")}, 404),
        ):
            with self.subTest(suffix=suffix, params=params):
                self.assertEqual(self.client.get("/api/strategies/" + suffix, params=params).status_code, status)
        self.path.write_bytes(b"synthetic damaged file")
        self.assertEqual(self.client.get("/api/strategies").status_code, 503)
