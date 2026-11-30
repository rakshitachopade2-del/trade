"""Synthetic feed and download fixtures exercise the private brief without networking."""

import gzip
import io
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from backend.app import nse_earnings as nse
from backend.app.exchange_brief import collect, displayed_notices, read_brief
from backend.app.loader import IST
from backend.app.session_cutoff import CollectionEnded


FRIDAY = datetime(2026, 10, 30, 6, tzinfo=IST)
EQUITIES = b"SYMBOL,NAME OF COMPANY, SERIES\nTEST,Test Ltd, EQ\nOTHER,Other Ltd, EQ\n"
CONTRACT = gzip.compress(b"FinInstrmNm,OptnTp,DelFlg,TckrSymb,StartDt,XpryDt,ElgbltyNrmlMkt\n"
                         b"OPTSTK,CE,N,TEST,1400000000,1490000000,1\n"
                         b"OPTIDX,CE,N,TESTINDEX,1400000000,1490000000,1\n"
                         b"OPTSTK,CE,N,OLD,1400000000,1400000001,1\n"
                         b"OPTSTK,PE,Y,DELETED,1400000000,1490000000,1\n")


def rss(name, items):
    root = ET.Element("rss")
    channel = ET.SubElement(root, "channel")
    ET.SubElement(channel, "title").text = nse.FEEDS[name][1]
    for row in items:
        node = ET.SubElement(channel, "item")
        for k, v in row.items():
            ET.SubElement(node, k).text = v
    return ET.tostring(root)


def report(day, board="", announcements=""):
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr(f"bm{day:%d%m%Y}.txt", "COMPANY NAME    SYMBOL     : BM DATE    : BM PURPOSE\n" + board)
        z.writestr(f"an{day:%d%m%Y}.txt", "COMPANY NAME    SYMBOL     : ANNOUNCEMENTS\n" + announcements)
    return buf.getvalue()


def entry(description, at="30-Oct-2026 05:00:00", link=nse.CALENDAR):
    return dict(title="Test Limited", description=description, pubDate=at, link=link)


class ExchangeBriefTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "brief.sqlite"
        self.items = {name: [] for name in nse.FEEDS}
        self.downloads = []
        self.older = date(2026, 10, 15)
        self.time = FRIDAY
        self.calendar = []

    def fetch(self, url):
        self.downloads.append(url)
        if url.startswith(nse.CALENDAR_API + "?"):
            return json.dumps(self.calendar).encode()
        if url == nse.EQUITIES:
            return EQUITIES
        if "/content/fo/" in url:
            return CONTRACT
        if "/bhavcopy/pr/PR" in url:
            day = datetime.strptime(url.rsplit("PR", 1)[1][:6], "%d%m%y").date()
            if day != self.older:
                return report(day)
            # The dated report contains advance notices several weeks before the target window.
            return report(day, "Test Limited TEST : 01-NOV-2026 : Financial Results To consider results for the period ended September 30, 2026\n",
                          "Test Limited TEST : Board Meeting Intimation Test Limited has informed the Exchange about Board Meeting to be held on 01-Nov-2026 to consider Quarterly Financial results.\n")
        for name in nse.FEEDS:
            if url == nse.feed_url(name):
                return rss(name, self.items[name])
        raise AssertionError(url)

    def run_brief(self):
        return collect(self.path, lambda: self.time, self.fetch)

    def test_close_blocks_late_starts_and_stops_in_progress_brief(self):
        self.run_brief()
        self.time = FRIDAY.replace(hour=15, minute=30)
        self.downloads.clear()
        with self.assertRaises(CollectionEnded):
            self.run_brief()
        self.assertEqual(self.downloads, [])
        self.time -= timedelta(seconds=1)
        def last_request(url):
            self.time += timedelta(seconds=1)
            return self.fetch(url)
        with self.assertRaises(CollectionEnded):
            collect(self.path, lambda: self.time, last_request)
        self.assertEqual(len(self.downloads), 1)
        self.assertEqual(read_brief(self.path, self.time)["as_of"], FRIDAY.isoformat())

    def test_calendar_cross_checks_eligible_meetings_without_backdating(self):
        def meeting(symbol, day, purpose):
            return dict(symbol=symbol, date=day, purpose=purpose, bm_desc="")
        self.calendar = [
            meeting("TEST", "30-Oct-2026", "Fund Raising"),
            meeting("TEST", "31-Oct-2026", "Annual results"),
            meeting("OTHER", "01-Nov-2026", "Quarterly results"),
            meeting("TEST", "01-Nov-2026", "Quarterly and annual financial results"),
            meeting("TEST", "02-Nov-2026", "Financial results"),
        ]
        before = self.run_brief()
        check = before["calendar_check"]
        self.assertEqual(check["source_url"], nse.CALENDAR_API + "?from_date=30-10-2026&to_date=02-11-2026")
        self.assertEqual((check["status"], check["window_rows"], check["eligible_rows"]), ("checked", 5, 4))
        self.assertEqual(check["observed_at"], FRIDAY.isoformat())
        self.assertEqual(check["unresolved"], [
            dict(symbol="TEST", event_date="2026-11-02", purpose="Financial results")])
        self.assertEqual(before["status"], "partial")
        self.assertEqual([e["event_date"] for e in before["events"]], ["2026-11-01"])
        self.assertEqual(read_brief(self.path, FRIDAY - timedelta(seconds=1))["status"], "not_run")
        self.time += timedelta(hours=1)
        self.calendar.clear()
        after = self.run_brief()
        self.assertEqual(after["status"], "ready")
        self.assertEqual(after["calendar_check"]["window_rows"], 0)
        self.assertEqual(read_brief(self.path, FRIDAY)["calendar_check"], check)

    def test_unusable_calendar_cannot_turn_into_a_verified_empty_calendar(self):
        for response in ({"error": "limited"}, [{"symbol": "", "date": "30-Oct-2026"}],
                         [{"symbol": "TEST", "date": "29-Oct-2026"}]):
            with self.subTest(response=response):
                self.calendar = response
                self.time += timedelta(minutes=1)
                result = self.run_brief()
                self.assertEqual(result["status"], "partial")
                self.assertEqual(result["calendar_check"]["status"], "unavailable")
                self.assertIsNone(result["calendar_check"]["window_rows"])
                self.assertEqual([e["event_date"] for e in result["events"]], ["2026-11-01"])

    def test_unspecified_agenda_is_left_for_review(self):
        self.calendar = [dict(symbol="TEST", date="02-Nov-2026", purpose="Other business matters",
                              bm_desc="To consider other business matters")]
        result = self.run_brief()
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["calendar_check"]["unresolved"], [
            dict(symbol="TEST", event_date="2026-11-02", purpose="Other business matters")])

    def test_cold_start_recovers_prior_notice_and_retains_it_without_backdating(self):
        original = self.run_brief()
        self.assertEqual(original["status"], "ready", original["message"])
        self.assertEqual(original["universe_count"], 1)
        self.assertEqual((original["window_start"], original["window_end"]), ("2026-10-30", "2026-11-02"))
        row, = original["events"]
        self.assertEqual((row["symbol"], row["event_date"], row["reported_on"]), ("TEST", "2026-11-01", "2026-10-15"))
        self.assertIsNone(row["published_at"])
        self.assertEqual(row["source_url"], nse.REPORT.format(self.older))
        self.assertEqual(row["available_at"], FRIDAY.isoformat())
        self.assertEqual(read_brief(self.path, FRIDAY - timedelta(minutes=1))["status"], "not_run")
        self.downloads.clear()
        self.time += timedelta(hours=1)
        second = self.run_brief()
        self.assertEqual(second["events"][0]["available_at"], FRIDAY.isoformat())
        self.assertFalse(any("/bhavcopy/" in url for url in self.downloads))
        stale = read_brief(self.path, FRIDAY + timedelta(days=1))
        self.assertEqual(stale["status"], "stale")
        self.assertEqual(stale["window_start"], original["window_start"])

    def test_revision_and_cancellation_survive_feed_rotation(self):
        self.run_brief()
        self.items["NSE board meetings"] = [entry("Quarterly Financial Results: Board meeting rescheduled from 01-Nov-2026 to 02-Nov-2026.")]
        self.time += timedelta(hours=1)
        second = self.run_brief()
        self.assertEqual([(e["event_date"], e["status"]) for e in second["events"]], [("2026-11-02", "rescheduled")])
        self.items["NSE board meetings"] = [entry("Board meeting cancelled. Meeting Date: 02-Nov-2026", at="30-Oct-2026 08:00:00")]
        self.time += timedelta(hours=2)
        self.assertEqual(self.run_brief()["events"], [])
        self.items["NSE board meetings"] = []
        self.time += timedelta(minutes=1)
        self.assertEqual(self.run_brief()["events"], [])

    def test_only_explicit_quarters_and_release_dates_enter_brief(self):
        raw = entry("PERIOD:Quarterly | PERIOD ENDED:30-Jun-2026")
        self.items["NSE financial results"] = [raw, entry("PERIOD:Annual | PERIOD ENDED:31-Mar-2026"),
                                               dict(raw, title="Other Ltd")]
        result = self.run_brief()
        filings = [e for e in result["events"] if e["status"] == "published"]
        self.assertEqual([(e["symbol"], e["event_date"], e["period"]) for e in filings],
                         [("TEST", "2026-10-30", "2026-06-30")])
        self.time += timedelta(minutes=1)
        self.items["NSE financial results"] = [dict(raw, pubDate="30-Oct-2026 07:00:00")]
        self.assertEqual(self.run_brief()["status"], "partial")

    def test_inline_xbrl_meeting_and_structured_integrated_result(self):
        link = "https://nsearchives.nseindia.in/corporate/ixbrl/notice.html"
        data = b"""<html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL">
          <ix:nonNumeric name="x:NSESymbol">TEST</ix:nonNumeric>
          <ix:nonNumeric name="x:Agenda1">Financial results</ix:nonNumeric>
          <ix:nonNumeric name="x:ReportingPeriodType">Quarterly</ix:nonNumeric>
          <ix:nonNumeric name="x:DateOfProposedMeeting">02-11-2026</ix:nonNumeric>
        </html>"""
        n = nse.rss_notice(entry("Board Meeting Intimation", link=link), "NSE board meetings", {"testlimited": "TEST"},
                           {"TEST"}, FRIDAY, lambda _: data)
        self.assertEqual((n["status"], n["event_date"]), ("scheduled", "2026-11-02"))
        xbrl = b"<x><Symbol>TEST</Symbol><TypeOfReportingPeriod>Quarterly</TypeOfReportingPeriod><DateOfEndOfReportingPeriod>2026-09-30</DateOfEndOfReportingPeriod></x>"
        result = nse.rss_notice(entry("Integrated Filing- Financials|Original|", link=link), "NSE integrated filings",
                                {"testlimited":"TEST"}, {"TEST"}, FRIDAY, lambda _: xbrl)
        self.assertEqual(result["period"], "2026-09-30")
        self.assertEqual(result["status"], "published")

    def test_source_outage_and_missing_universe_do_not_claim_empty_coverage(self):
        success = self.run_brief()
        self.time += timedelta(hours=1)
        def failing(url):
            if url == nse.feed_url("NSE board meetings"):
                raise HTTPError(url, 403, "Denied", {}, io.BytesIO())
            return self.fetch(url)
        partial = collect(self.path, lambda: self.time, failing)
        self.assertEqual(partial["status"], "partial")
        self.assertEqual(partial["events"], success["events"])
        self.assertEqual(partial["last_success_at"], success["as_of"])
        def offline(url):
            raise OSError("offline")
        self.time += timedelta(hours=1)
        unavailable = collect(self.path, lambda: self.time, offline)
        self.assertEqual(unavailable["status"], "unavailable")
        self.assertIsNone(unavailable["universe_count"])
        self.assertEqual(unavailable["last_success_at"], success["as_of"])

    def test_ambiguous_annual_and_unrelated_amendments(self):
        day = date(2026, 10, 15)
        blob = report(day, "Test Limited TEST : 01-NOV-2026 : Financial Results To consider financial results for period ended September 30, 2026\n"
                     "Annual Company OTHER : 01-NOV-2026 : Financial Results for the year ended 31 March 2026\n")
        confirmed, pending = nse.report_meetings(blob, day, FRIDAY)
        self.assertEqual(confirmed, [])
        self.assertEqual(pending, [("TEST", "2026-11-01")])
        original = nse.notice("TEST", date(2026, 11, 1), "scheduled", True, None, None,
                              "Test source", "https://example.invalid/test", None, FRIDAY)
        extra = dict(original, status="cancelled", confirmed=False, event_date="2026-11-02")
        remaining = displayed_notices([original, extra], {"TEST"}, "2026-10-30", "2026-11-02")
        self.assertEqual(len(remaining), 1)


    def test_two_periods_reported_on_the_same_day_are_distinct(self):
        self.items["NSE financial results"] = [
            entry("PERIOD:Quarterly | PERIOD ENDED:30-Jun-2026"),
            entry("PERIOD:Quarterly | PERIOD ENDED:30-Sep-2026"),
        ]
        result = self.run_brief()
        self.assertEqual([e["period"] for e in result["events"] if e["status"] == "published"],
                         ["2026-06-30", "2026-09-30"])

    def test_same_time_snapshot_is_immutable_and_database_private(self):
        first = self.run_brief()
        self.items["NSE financial results"] = [entry("PERIOD:Quarterly | PERIOD ENDED:30-Jun-2026")]
        self.assertEqual(self.run_brief(), first)
        self.assertEqual(read_brief(self.path, self.time), first)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_month_only_period_can_match_exact_date_on_later_filing(self):
        record_day = date(2026, 10, 15)
        rows, _ = nse.report_meetings(report(record_day, "", "Test Limited TEST : Board Meeting Intimation Test Limited has informed the Exchange about Board Meeting to be held on 01-Nov-2026 to consider Financial results for the Quarterly ended September 2026.\n"),
                                      record_day, FRIDAY)
        self.assertEqual(rows[0]["period"], "2026-09")
        amended = dict(rows[0], event_date="2026-11-02", status="rescheduled", period="2026-09-30", reported_on="2026-10-16")
        result = displayed_notices(rows+[amended], {"TEST"}, "2026-10-30", "2026-11-02")
        self.assertEqual([(n["event_date"], n["period"]) for n in result], [("2026-11-02", "2026-09-30")])
