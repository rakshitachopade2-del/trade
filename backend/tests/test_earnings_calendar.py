import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from backend.app.loader import DEMO_DIRECTORY


FRIDAY_BRIEF = "2026-10-30T06:00:00+05:30"
NOTICE = {
    "notice_id": "notice-1",
    "event_id": "meeting-1",
    "symbol": "DEMO_ALPHA",
    "period": "Synthetic quarter",
    "status": "scheduled",
    "event_date": "2026-11-02",
    "published_at": "2026-10-28T10:00:00+05:30",
    "available_at": "2026-10-28T10:01:00+05:30",
    "source": "Synthetic test notice",
    "source_url": "https://example.invalid/test-notice",
}


class EarningsCalendarTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        for filename in ("instruments.csv", "eligibility.csv"):
            shutil.copy(DEMO_DIRECTORY / filename, self.directory / filename)
        self.write_notices(NOTICE)

    def write_notices(self, *notices):
        with (self.directory / "earnings_notices.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=NOTICE.keys())
            writer.writeheader()
            writer.writerows(notices)

    def run_calendar(self, as_of=FRIDAY_BRIEF):
        return subprocess.run(
            [sys.executable, "-m", "backend.app.earnings_calendar",
             "--directory", str(self.directory), "--as-of", as_of],
            capture_output=True, text=True, check=False,
        )

    def brief(self, as_of=FRIDAY_BRIEF):
        command = self.run_calendar(as_of)
        self.assertEqual(command.returncode, 0, command.stderr)
        return json.loads(command.stdout)

    def test_window_starts_on_local_date_and_ends_on_next_weekday(self):
        cases = [
            ("2026-10-29T06:00:00+05:30", "2026-10-29", "2026-10-30"),
            ("2026-10-29T20:00:00Z", "2026-10-30", "2026-11-02"),
            ("2026-10-31T06:00:00+05:30", "2026-10-31", "2026-11-02"),
            ("2026-11-01T06:00:00+05:30", "2026-11-01", "2026-11-02"),
            ("2026-11-02T06:00:00+05:30", "2026-11-02", "2026-11-03"),
        ]
        for as_of, start, end in cases:
            with self.subTest(as_of=as_of):
                report = self.brief(as_of)
                self.assertEqual((report["window_start"], report["window_end"]), (start, end))

    def test_friday_includes_each_weekend_date_and_both_endpoints(self):
        dates = ["2026-10-29", "2026-10-30", "2026-10-31", "2026-11-01", "2026-11-02", "2026-11-03"]
        self.write_notices(*[
            dict(NOTICE, notice_id=f"notice-{date}", event_id=f"meeting-{date}", event_date=date)
            for date in reversed(dates)
        ])
        report = self.brief()
        self.assertEqual([event["event_date"] for event in report["events"]], dates[1:-1])
        self.assertEqual(report["as_of"], FRIDAY_BRIEF)
        self.assertEqual(report["mode"], "unverified_import")
        self.assertTrue(report["rule_version"])

    def test_reschedule_takes_effect_at_availability_and_suppresses_old_date(self):
        later = dict(NOTICE, notice_id="revision", status="rescheduled", event_date="2026-11-03",
                     published_at="2026-10-30T05:55:00+05:30", available_at="2026-10-30T06:01:00+05:30")
        self.write_notices(later, NOTICE)
        self.assertEqual(self.brief()["events"][0]["notice_id"], NOTICE["notice_id"])
        self.assertEqual(self.brief(later["available_at"])["events"], [])
        self.assertEqual(self.brief()["events"][0]["event_date"], NOTICE["event_date"])

    def test_late_older_notice_does_not_reinstate_cancelled_event(self):
        cancelled = dict(NOTICE, notice_id="cancellation", status="cancelled",
                         published_at="2026-10-29T10:00:00+05:30", available_at="2026-10-29T10:01:00+05:30")
        self.write_notices(cancelled, dict(NOTICE, available_at=FRIDAY_BRIEF))
        self.assertEqual(self.brief()["events"], [])

    def test_published_result_carries_its_own_source_and_first_seen_time(self):
        scheduled = dict(NOTICE, event_date="2026-10-30")
        filing = dict(scheduled, notice_id="filing", status="published", source="Synthetic results filing",
                      source_url="https://example.invalid/filing", published_at="2026-10-30T09:00:00+05:30",
                      available_at="2026-10-30T09:05:00+05:30")
        self.write_notices(scheduled, filing)
        self.assertEqual(self.brief(filing["published_at"])["events"][0]["status"], "scheduled")
        event = self.brief(filing["available_at"])["events"][0]
        self.assertEqual({key: event[key] for key in filing}, filing)

    def test_unknown_ineligible_and_expired_eligibility_remove_events(self):
        with (self.directory / "eligibility.csv").open("a", newline="") as handle:
            csv.writer(handle).writerow(["DEMO_DELTA", "eligible", "2026-10-30T00:00:00+05:30",
                                         "2026-10-31T00:00:00+05:30", "2026-10-30T06:30:00+05:30",
                                         "Synthetic test correction"])
        self.write_notices(*[
            dict(NOTICE, symbol=symbol, notice_id=f"notice-{symbol}", event_id=f"meeting-{symbol}")
            for symbol in ("DEMO_ALPHA", "DEMO_GAMMA", "DEMO_DELTA")
        ])
        self.assertEqual([event["symbol"] for event in self.brief()["events"]], ["DEMO_ALPHA"])
        corrected = self.brief("2026-10-30T06:30:00+05:30")
        self.assertEqual({event["symbol"] for event in corrected["events"]}, {"DEMO_ALPHA", "DEMO_DELTA"})
        self.assertEqual(self.brief("2026-10-31T00:00:00+05:30")["events"], [])

    def test_identical_notices_deduplicate_and_conflicting_ids_fail(self):
        self.write_notices(NOTICE, NOTICE)
        self.assertEqual(len(self.brief()["events"]), 1)
        self.write_notices(NOTICE, dict(NOTICE, event_date="2026-10-31"))
        command = self.run_calendar()
        self.assertNotEqual(command.returncode, 0)
        self.assertIn("earnings_notices.csv", command.stderr)
