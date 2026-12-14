import json
import unittest
from datetime import date, datetime, time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import freshness as f
from backend.app.loader import IST
from backend.app.main import app


def at(day, hour, minute, second=0):
    return datetime(2026, 12, day, hour, minute, second, tzinfo=IST)


def iso(value):
    return value.isoformat()


FULL = {"done": 218, "total": 218}
RUNNING = {"state": "running", "started_at": iso(at(4, 10, 6)), "next_at": None, "message": "Collecting."}


class CalendarTest(unittest.TestCase):
    def test_nse_2026_holidays_from_the_circular(self):
        self.assertFalse(f.trading_day(date(2026, 11, 10)))  # Diwali-Balipratipada
        self.assertFalse(f.trading_day(date(2026, 11, 24)))  # Guru Nanak Jayanti
        self.assertFalse(f.trading_day(date(2026, 12, 25)))
        self.assertFalse(f.trading_day(date(2026, 12, 5)))  # Saturday
        self.assertTrue(f.trading_day(date(2026, 12, 1)))
        self.assertIsNone(f.trading_day(date(2027, 1, 4)))  # No 2027 list loaded yet

    def test_next_session_skips_weekend_and_holiday(self):
        self.assertEqual(f.next_session_bar(at(24, 16, 0)), at(28, 9, 20))  # Thu -> Fri 25 holiday -> Mon 28
        self.assertEqual(f.next_session_bar(at(4, 8, 0)), at(4, 9, 20))
        self.assertIsNone(f.next_session_bar(at(31, 16, 0)))  # 2027 is unknown


class IntradayTest(unittest.TestCase):
    def scan(self, now, cutoff, finished=None, worker=None, coverage=FULL):
        return f.intraday(now, cutoff=iso(cutoff), finished=iso(finished or cutoff), worker=worker, coverage=coverage)

    def test_fresh_reports_the_cutoff_and_next_update(self):
        result = self.scan(at(4, 10, 3), at(4, 10, 0), at(4, 10, 2))
        self.assertEqual(result["state"], "fresh")
        self.assertEqual(result["data_cutoff"], iso(at(4, 10, 0)))
        self.assertEqual(result["next_expected"], iso(at(4, 10, 7)))
        self.assertIsNone(result["reason"])

    def test_crossing_the_stale_threshold(self):
        self.assertEqual(self.scan(at(4, 10, 12), at(4, 10, 0))["state"], "fresh")
        stale = self.scan(at(4, 10, 12, 1), at(4, 10, 0))
        self.assertEqual(stale["state"], "stale")
        self.assertIn("12 min old", stale["reason"])

    def test_running_worker_is_updating_and_keeps_the_previous_cutoff(self):
        result = self.scan(at(4, 10, 7), at(4, 10, 0), worker=RUNNING)
        self.assertEqual(result["state"], "updating")
        self.assertEqual(result["data_cutoff"], iso(at(4, 10, 0)))
        self.assertEqual(result["analysis_started"], iso(at(4, 10, 6)))

    def test_late_run_is_stale_not_updating(self):
        self.assertEqual(self.scan(at(4, 10, 30), at(4, 10, 0), worker=RUNNING)["state"], "stale")

    def test_1_dec_afternoon_scan_fails_below_80_percent(self):
        # Recorded 1 Dec 13:24:58: bar 13:05, cycle_deadline for all 218 stocks.
        result = self.scan(at(1, 13, 25), at(1, 13, 5), at(1, 13, 24, 58), coverage={"done": 0, "total": 218})
        self.assertEqual(result["state"], "failed")
        self.assertEqual(result["reason"], "Scan failed: 0 of 218 stocks priced at 13:05. Results unavailable.")
        # 175 of 218 is 80.3%, enough to rank.
        self.assertEqual(self.scan(at(1, 12, 6), at(1, 12, 5), coverage={"done": 175, "total": 218})["state"], "fresh")

    def test_worker_error_fails(self):
        result = self.scan(at(4, 10, 3), at(4, 10, 0), worker={"state": "error", "message": "x"})
        self.assertEqual(result["state"], "failed")

    def test_market_closed_after_the_last_bar_and_on_holidays(self):
        closed = self.scan(at(1, 16, 0), at(1, 15, 10), coverage={"done": 0, "total": 218})
        self.assertEqual(closed["state"], "market_closed")
        self.assertEqual(closed["reason"], "Market closed. Last data 15:10 on Tue 1 Dec. "
                                           "That scan failed: 0 of 218 stocks priced at 15:10.")
        self.assertEqual(closed["next_expected"], iso(at(2, 9, 20)))
        holiday = self.scan(at(25, 11, 0), at(24, 15, 15))
        self.assertEqual(holiday["state"], "market_closed")
        self.assertEqual(holiday["next_expected"], iso(at(28, 9, 20)))

    def test_not_started_when_today_has_no_data(self):
        result = f.intraday(at(3, 10, 0), cutoff=iso(at(1, 15, 10)), finished=iso(at(1, 15, 26)),
                            worker={}, coverage=FULL)
        self.assertEqual(result["state"], "not_started")
        self.assertIn("not started today", result["reason"])
        # The 1 Dec 15:10 scan priced nothing. On 3 Dec the tab must still say so.
        after_failure = f.intraday(at(3, 10, 0), cutoff=iso(at(1, 15, 10)), finished=iso(at(1, 15, 26)),
                                   worker={}, coverage={"done": 0, "total": 218})
        self.assertTrue(after_failure["reason"].endswith(
            "The last saved scan failed: 0 of 218 stocks priced at 15:10 on Tue 1 Dec."))
        waiting = f.intraday(at(3, 9, 40), cutoff=None, finished=None,
                             worker={"state": "waiting", "message": "Waiting for Kite sign-in."})
        self.assertEqual((waiting["state"], waiting["reason"]), ("not_started", "Waiting for Kite sign-in."))
        first = f.intraday(at(3, 9, 16), cutoff=None, finished=None, worker={})
        self.assertEqual(first["next_expected"], iso(at(3, 9, 20)))

    def test_alerts_pause_with_the_scanner(self):
        scanner = self.scan(at(1, 13, 25), at(1, 13, 5), coverage={"done": 0, "total": 218})
        self.assertTrue(f.paused_alerts(scanner)["reason"].startswith("Scanner alerts paused. Scan failed"))
        fresh = self.scan(at(4, 10, 3), at(4, 10, 0))
        self.assertIs(f.paused_alerts(fresh), fresh)

    def test_coverage_counts_priced_stocks_not_ranked_ones(self):
        warming = {"coverage": {"A": "warming_up", "B": "missing_previous_session", "C": "known_ex_date"}}
        self.assertEqual(f.scan_coverage(warming), {"done": 3, "total": 3})
        failed = {"coverage": {"A": "cycle_deadline", "B": "price_request_failed", "C": "qualified"}}
        self.assertEqual(f.scan_coverage(failed), {"done": 1, "total": 3})
        self.assertIsNone(f.scan_coverage({"coverage": {}}))


class DailyBriefTest(unittest.TestCase):
    def test_previous_day_is_stale_and_only_explicit_schedule_is_reported(self):
        yesterday = iso(at(2, 6, 4))
        previous = f.daily_brief(at(3, 5, 29), finished=yesterday, status="partial", worker={})
        self.assertEqual(previous["state"], "stale")
        self.assertIsNone(previous["next_expected"])
        planned = iso(at(4, 8, 25))
        stale = f.daily_brief(at(3, 7, 30), finished=yesterday, status="partial", worker={"next_at": planned})
        self.assertEqual(stale["state"], "stale")
        self.assertEqual(stale["next_expected"], planned)
        today = f.daily_brief(at(3, 9, 0), finished=iso(at(3, 6, 3)), status="ready", worker={})
        self.assertEqual(today["state"], "fresh")

    def test_3_dec_every_source_failed(self):
        result = f.daily_brief(at(3, 9, 0), finished=iso(at(3, 6, 4)), status="unavailable", worker={})
        self.assertEqual(result["state"], "failed")
        self.assertEqual(result["reason"], "Every source failed at 06:04 on Thu 3 Dec.")

    def test_not_started_and_updating(self):
        self.assertEqual(f.daily_brief(at(3, 9, 0), finished=None, status="not_run", worker={})["state"], "not_started")
        running = {"state": "running", "started_at": iso(at(4, 6, 0))}
        result = f.daily_brief(at(4, 6, 1), finished=iso(at(3, 6, 3)), status="ready", worker=running)
        self.assertEqual(result["state"], "updating")
        self.assertEqual(result["data_cutoff"], iso(at(3, 6, 3)))


class EndpointTest(unittest.TestCase):
    """Every live endpoint carries the block. Pinned historical reads carry null."""

    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        root = Path(directory)
        from backend.app import exchange_brief, kite_capture_data, live_scanner, paper_trial, workspace_alerts
        for module in (kite_capture_data, live_scanner, workspace_alerts):
            self.enterContext(patch.object(module, "DATABASE", root / "kite.sqlite"))
        self.enterContext(patch.object(paper_trial, "LEDGER", root / "paper.sqlite3"))
        self.enterContext(patch.object(exchange_brief, "database", lambda: root / "brief.sqlite3"))
        self.client = TestClient(app, base_url="http://127.0.0.1:8000")

    def test_live_endpoints_include_freshness(self):
        for path in ("/api/workspace/charts", "/api/workspace/relative-moves", "/api/workspace/earnings",
                     "/api/workspace/alerts", "/api/research/paper-tests"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                block = response.json()["freshness"]
                self.assertIn(block["state"], {"fresh", "updating", "stale", "failed", "market_closed", "not_started"})
                self.assertEqual(set(block), {"state", "data_cutoff", "analysis_started", "analysis_finished",
                                              "next_expected", "coverage", "reason", "rule_version"})

    def test_pinned_capture_has_no_live_freshness(self):
        response = self.client.get("/api/workspace/charts", params={"as_of": "2026-12-01T12:00:00+05:30"})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["freshness"])


if __name__ == "__main__":
    unittest.main()
