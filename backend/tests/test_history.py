"""HTTP checks for blind/reveal isolation, using a temporary fictional archive."""

import csv
import hashlib
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import history
from backend.app.chart_trial import LAG, STEP
from backend.app.loader import IST
from backend.app.main import app


SOURCE = "Synthetic historical API fixture"
FRIDAY = datetime(2025, 10, 10, 9, 15, tzinfo=IST)
MONDAY = datetime(2025, 10, 13, 9, 15, tzinfo=IST)
CUTOFF = MONDAY.replace(hour=11, minute=0)
SCAN = (CUTOFF + LAG).isoformat()


class HistoricalApiTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(history, "PRIVATE_DATA", root))
        self.directory = root / "chart-pilot"
        self.directory.mkdir()
        self.client = self.enterContext(TestClient(app))
        (self.directory / "membership_sessions.csv").write_text("date,kind\n2025-10-10,regular\n2025-10-13,regular\n")
        (self.directory / "membership_ex_dates.csv").write_text("symbol,date,known_on,source\n")
        (self.directory / "membership.csv").write_text(
            "symbol,status,effective_from,effective_to,available_at,source\n"
            f"INFY,eligible,{FRIDAY.isoformat()},,{FRIDAY.isoformat()},{SOURCE}\n")
        self.write_prices()

    def write_prices(self, future_touch=False, late_last_close=False):
        bars = self.directory / "market_bars.csv"
        with bars.open("w", newline="") as stream:
            rows = csv.writer(stream)
            rows.writerow(("symbol", "bar_start", "bar_end", "available_at", "open", "high", "low", "close", "volume", "source"))
            for day, prices in [(FRIDAY, [110] * 75), (MONDAY, [110] * 20 + [101] + [106] * 7)]:
                for i, close in enumerate(prices):
                    start = day + i * STEP
                    end = start + STEP
                    available = end + LAG
                    if late_last_close and end == CUTOFF:
                        available += STEP
                    low = 100 if day == FRIDAY or (future_touch and i == 27) else close
                    high = 120 if day == FRIDAY else close
                    rows.writerow(("INFY", start, end, available, close, high, low, close, 1, SOURCE))
        check = {"date": "2025-10-10", "official_source": SOURCE,
                 "symbols": {"INFY": {"differences": {"low": 0, "open": 0, "high": 0}}}}
        (self.directory / "market_provenance.json").write_text(json.dumps({
            "revision": "synthetic-fixture", "sha256_bars": hashlib.sha256(bars.read_bytes()).hexdigest(),
            "pre_holdout_quality_check": check}))

    def test_future_changes_visible_only_after_reveal(self):
        query = {"as_of": SCAN}
        catalog = self.client.get("/api/history/october").json()
        self.assertEqual(catalog["as_of_times"][0], SCAN)
        self.assertNotIn("scans", catalog)
        self.assertNotIn("summary", catalog)
        blind = self.client.get("/api/history/october/scan", params=query).json()
        self.assertEqual(blind["ranked"][0]["direction"], "support")
        self.assertNotIn("outcomes", blind)
        self.assertNotIn("summary", blind)
        bars = blind["charts"]["INFY"]
        self.assertEqual(len(bars), 21)
        self.assertEqual(bars[-1]["bar_end"], CUTOFF.isoformat())
        self.assertTrue(all(b["available_at"] <= SCAN for b in bars))
        query["symbol"] = "INFY"
        reveal = self.client.get("/api/history/october/reveal", params=query).json()
        self.assertIs(reveal["level_visited"], False)
        self.assertEqual(len(reveal["future_bars"]), 7)
        self.assertEqual(reveal["future_bars"][0]["bar_end"], reveal["window_start"])
        self.assertEqual(reveal["future_bars"][-1]["bar_end"], reveal["window_end"])
        self.write_prices(future_touch=True)
        self.assertEqual(self.client.get("/api/history/october/scan", params={"as_of": SCAN}).json(), blind)
        changed = self.client.get("/api/history/october/reveal", params=query).json()
        self.assertIs(changed["level_visited"], True)
        self.assertEqual(changed["summary"]["by_method"]["indicators"]["visited"], 1)

    def test_late_last_candle_cannot_appear_in_blind_chart(self):
        self.write_prices(late_last_close=True)
        response = self.client.get("/api/history/october/scan", params={"as_of": SCAN})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["coverage"]["INFY"], "missing_or_late_bars")
        self.assertEqual(response.json()["charts"], {})
        self.assertEqual(response.json()["ranked"], [])

    def test_missing_archive_or_invalid_request_has_no_fallback(self):
        for path, params, status in (
            ("/api/history/november", {}, 503), ("/api/history/unknown", {}, 404),
            ("/api/history/october/scan", {"as_of": "2025-10-13T11:01:00"}, 422),
            ("/api/history/october/scan", {"as_of": CUTOFF.isoformat()}, 404),
            ("/api/history/october/reveal", {"as_of": SCAN, "symbol": "UNRANKED"}, 404),
        ):
            with self.subTest(path=path, params=params):
                self.assertEqual(self.client.get(path, params=params).status_code, status)
        self.assertEqual(self.client.get("/api/history/october").status_code, 200)
        with (self.directory / "market_bars.csv").open("a") as stream:
            stream.write("\n")
        self.assertEqual(self.client.get("/api/history/october").status_code, 503)
