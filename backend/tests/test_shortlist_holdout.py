"""Frozen-ledger and HTTP checks using only labelled synthetic prices and sources."""

import csv
import hashlib
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import main, shortlist_holdout as holdout
from backend.app.chart_trial import STEP
from backend.app.loader import IST, DataValidationError


SOURCE = "Synthetic shortlist holdout test fixture"
SYMBOLS = ("TEST_A", "TEST_B")
DATES = [date(2025, 11, 28), *(date(2025, 12, day) for day in range(1, 5))]
SPECIAL_HEADER = "symbol,date,known_on,reason,source\n"
ROUTE = "/api/research/shortlist-tests"


class HoldoutTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.directory = self.root / "shortlist-december"
        self.directory.mkdir()
        self.enterContext(patch.object(holdout, "NOVEMBER_STOCKS", SYMBOLS))
        self.enterContext(patch.object(main, "PRIVATE_DATA", self.root))

    def write_inputs(self):
        bars = self.directory / "market_bars.csv"
        with bars.open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("symbol", "bar_start", "bar_end", "open", "high", "low", "close", "volume", "source"))
            for day in DATES:
                session = datetime.combine(day, time(9, 15), IST)
                for symbol in SYMBOLS:
                    for i in range(75):
                        start = session + i * STEP
                        price = 109 if i % 2 else 110
                        writer.writerow((symbol, start, start + STEP, price, 120, 100, price, 1, SOURCE))
        origin = {"revision": "synthetic-v1", "sha256_bars": hashlib.sha256(bars.read_bytes()).hexdigest(),
                  "pre_holdout_quality_check": {"date": DATES[0].isoformat(), "official_source": SOURCE,
                  "symbols": {s: {"differences": {"open": 0, "high": 0, "low": 0}} for s in SYMBOLS}}}
        (self.directory / "market_provenance.json").write_text(json.dumps(origin))
        (self.directory / "membership_provenance.json").write_text(json.dumps({"source": SOURCE}))
        opened = datetime.combine(DATES[0], time(9, 15), IST)
        (self.directory / "membership.csv").write_text(
            "symbol,status,effective_from,effective_to,available_at,source\n"
            + "".join(f"{s},eligible,{opened.isoformat()},,{opened.isoformat()},{SOURCE}\n" for s in SYMBOLS))
        (self.directory / "membership_sessions.csv").write_text(
            "date,kind\n" + "".join(f"{day},regular\n" for day in DATES))
        (self.directory / "membership_ex_dates.csv").write_text("symbol,date,known_on,source\n")
        (self.directory / "membership_unusable_sessions.csv").write_text(
            SPECIAL_HEADER + f"TEST_A,2025-12-02,2025-12-01,synthetic late open,{SOURCE}\n")

    def test_simultaneous_identical_freezes_and_conflicting_revision(self):
        path = self.directory / "immutable.json"
        record = {"source": SOURCE, "picks": ["TEST_A"]}
        with ThreadPoolExecutor(max_workers=4) as workers:
            list(workers.map(lambda _: holdout.save_once(path, record), range(8)))
        saved = path.read_bytes()
        self.assertEqual(json.loads(saved), record)
        with self.assertRaisesRegex(ValueError, "differs"):
            holdout.save_once(path, {**record, "picks": []})
        self.assertEqual(path.read_bytes(), saved)
        self.assertEqual(list(self.directory.iterdir()), [path])

    def test_advance_notice_filters_only_affected_stock_current_and_reference_sessions(self):
        self.write_inputs()
        holdout.run(self.directory, "december")
        saved = json.loads((self.directory / holdout.BLIND_FILE).read_bytes())
        rows = saved["scans"]
        self.assertEqual({scan["as_of"][:10] for scan in rows}, {str(day) for day in DATES[1:]})
        for scan in rows:
            with self.subTest(as_of=scan["as_of"]):
                blocked = scan["as_of"][:10] in {"2025-12-02", "2025-12-03"}
                self.assertEqual(scan["coverage"]["TEST_A"] == "nonregular_stock_session_or_reference", blocked)
                self.assertEqual("TEST_A" in scan["targets"], not blocked)
                self.assertIn("TEST_B", scan["targets"])
        self.assertFalse((self.directory / holdout.REPORT_FILE).exists())

    def test_same_day_or_later_notice_fails_closed(self):
        path = self.directory / "membership_unusable_sessions.csv"
        for known in ("2025-12-02", "2025-12-03"):
            with self.subTest(known=known):
                path.write_text(SPECIAL_HEADER + f"TEST_A,2025-12-02,{known},late notice,{SOURCE}\n")
                with self.assertRaisesRegex(DataValidationError, "known in advance"):
                    holdout.unusable_sessions(self.directory)

    def test_score_requires_matching_frozen_ledger(self):
        self.write_inputs()
        with self.assertRaises(FileNotFoundError):
            holdout.run(self.directory, "december", score=True)
        holdout.run(self.directory, "december")
        ledger = self.directory / holdout.BLIND_FILE
        saved = json.loads(ledger.read_bytes())
        saved["scans"].pop()
        ledger.write_text(json.dumps(saved))
        with self.assertRaisesRegex(ValueError, "saved blind ledger does not match"):
            holdout.run(self.directory, "december", score=True)
        self.assertFalse((self.directory / holdout.REPORT_FILE).exists())

    def test_read_only_http_summary_missing_and_completed_studies(self):
        with TestClient(main.app) as client:
            result = client.get(ROUTE)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json(), {"studies": [], "missing_periods": ["december", "february"]})
            self.write_inputs()
            holdout.run(self.directory, "december")
            self.assertEqual(client.get(ROUTE).json()["studies"], [])
            self.assertFalse((self.directory / holdout.REPORT_FILE).exists())
            metadata = holdout.run(self.directory, "december", score=True)
            summary = client.get(ROUTE)
            self.assertEqual(summary.status_code, 200)
            self.assertEqual(summary.json()["missing_periods"], ["february"])
            study, = summary.json()["studies"]
            self.assertEqual(study["blind_sha256"], metadata["blind_sha256"])
            self.assertEqual(study["session_count"], len(DATES) - 1)
            self.assertEqual(study["sources"], [SOURCE])
            self.assertNotIn("scans", study)
            self.assertNotIn("days", study)

    def test_http_rejects_corrupt_and_wrong_period_reports(self):
        path = self.directory / holdout.REPORT_FILE
        self.write_inputs()
        holdout.run(self.directory, "december")
        holdout.run(self.directory, "december", score=True)
        valid = json.loads(path.read_bytes())
        responses = {"invalid_json": "{broken json", "wrong_shape": "[]", "missing_fields": "{}",
                     "wrong_study": json.dumps({**valid, "study": "february-shortlist-v1"}),
                     "wrong_start": json.dumps({**valid, "evaluation_start": "2026-02-09"}),
                     "wrong_end": json.dumps({**valid, "evaluation_end": "2026-02-27"})}
        with TestClient(main.app) as client:
            for reason, raw in responses.items():
                with self.subTest(reason=reason):
                    path.write_text(raw)
                    response = client.get(ROUTE)
                    self.assertEqual(response.status_code, 503)
                    self.assertNotIn(str(self.directory), response.text)
