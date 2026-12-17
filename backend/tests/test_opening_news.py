"""Fictional feed versions and stock observations. No network or broker connection."""

from contextlib import closing
from copy import deepcopy
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from backend.app import catalyst_sources as feeds, live_scanner, opening_news as news, opening_news_demo
from backend.app.loader import IST

START = datetime(2026, 12, 16, 9, 15, tzinfo=IST)
END = START + timedelta(minutes=15)
AT = END + timedelta(minutes=1)
LATER = END + timedelta(minutes=20)
ROW = dict(symbol="DEMO", sector_excess_pp=-1, stock_return_pct=-1.4, sector_peer_count=3,
           start=START.isoformat(), available_at=AT.isoformat())


def item(title, published=START, seen=AT, symbol="DEMO", **fields):
    return dict(dict(id="synthetic", symbol=symbol, scope="company", title=title, summary="",
                     source="nse_announcements", source_label="Synthetic exchange", source_kind="company_filing",
                     url="https://nsearchives.nseindia.com/corporate/SYNTHETIC.xml",
                     published_at=published.isoformat(), first_seen_at=seen.isoformat()), **fields)


def complete(checked=AT):
    return [dict(feeds.check(feed), checked_at=checked.isoformat(), status="ok",
                 covered_from=(START - news.HISTORY).isoformat()) for feed in feeds.FEEDS]


def window(end=END, observed=AT, start=START, published=AT):
    rows = [dict(ROW, start=start.isoformat()), dict(ROW, symbol="DEMO_B", start=start.isoformat())]
    return dict(status="available", evidence_at=observed.isoformat(), as_of=published.isoformat(),
                end=end.isoformat(), sector_top=rows, stock_top=list(reversed(rows)))


class OpeningAssessmentTests(TestCase):
    def assess(self, *items, checks=None, at=AT, row=ROW):
        return news.note(row, END, at, items, complete() if checks is None else checks)

    def test_real_clock_boundaries_and_no_future_items(self):
        original = self.assess()
        for other in (item("Wins a contract", seen=AT + timedelta(microseconds=1)),
                      item("Wins a contract", published=LATER, seen=LATER),
                      item("Wins a contract", published=START - news.HISTORY - timedelta(microseconds=1)),
                      item("Wins a contract", symbol="DEMO_B"), item("Wins a contract", scope="sector")):
            self.assertEqual(self.assess(other), original)
        for when, timing, kind in ((START, "before_move", "specific"),
                                   (END - timedelta(microseconds=1), "during_move", "specific"),
                                   (END, "after_move", "after_move")):
            r = self.assess(item("Wins a contract", when))
            self.assertEqual((r["lead"]["timing"], r["kind"]), (timing, kind))
        with self.assertRaises(ValueError):
            self.assess(item("Wins a contract", END, START))

    def test_all_feeds_must_cover_the_whole_window_for_no_match(self):
        clean = self.assess()
        self.assertEqual((clean["kind"], clean["coverage"]), ("no_match", "complete"))
        self.assertIn("weak explanation", clean["attention"])
        for checks in (complete()[:-1], complete(START), [dict(c, status="partial") for c in complete()],
                       [dict(c, covered_from=None, oldest_published_at=(START - news.HISTORY).isoformat(),
                             latest_published_at=START.isoformat()) for c in complete()]):
            result = self.assess(checks=checks)
            self.assertEqual((result["kind"], result["coverage"]), ("incomplete", "partial"))
            self.assertIn("unresolved", result["attention"])
        for checks in ([], complete(LATER), complete(START - timedelta(hours=2))):
            self.assertEqual(self.assess(checks=checks)["kind"], "unavailable")

    def test_sector_threshold_is_inclusive_symmetric_and_independent_of_stock_direction(self):
        for gap in (-1, 1, 1.4):
            self.assertIsNotNone(self.assess(row=dict(ROW, sector_excess_pp=gap))["attention"])
        for row in (dict(ROW, sector_peer_count=2), dict(ROW, sector_excess_pp=None),
                    dict(ROW, sector_excess_pp=-0.9999)):
            self.assertIsNone(self.assess(row=row)["attention"])
        self.assertIsNone(self.assess(item("Wins a contract"))["attention"])

    def test_attached_quarterly_filing_requires_matching_timely_evidence(self):
        attachment = dict(symbol="DEMO", reporting_period="Quarterly", period_end="2026-09-30",
                          observed_at=AT.isoformat(), quarterly_verified=True)
        release = item("Integrated Filing (Financial)", source="nse_integrated", attachment=attachment,
                       summary="Published quarterly financial results for the period ended 2026-09-30.")
        self.assertEqual(self.assess(release)["lead"]["classification"], "earnings_release")
        for field in (dict(quarterly_verified=False), dict(symbol="DEMO_B"), dict(reporting_period="Annual"),
                      dict(observed_at=LATER.isoformat()), dict(period_end="2026-12-31")):
            invalid = dict(release, attachment=dict(attachment, **field))
            self.assertEqual(self.assess(invalid)["kind"], "uncertain")
        for title in ("DEMO reports quarterly results", "Company has not approved its quarterly results"):
            self.assertEqual(self.assess(item(title))["kind"], "uncertain")

    def test_agenda_unsafe_sources_and_disputed_claims(self):
        agenda = item("Quarterly financial results filed", source="NSE announcements", notice_status="scheduled")
        self.assertEqual(self.assess(agenda)["kind"], "routine")
        fake = dict(agenda, notice_status="published", notice_period="2026-09-30", url="javascript:void(0)",
                    source="Fake", source_kind="news")
        self.assertEqual(self.assess(fake)["kind"], "uncertain")
        self.assertIsNone(self.assess(fake)["lead"]["url"])
        original = item("Wins an order")
        dispute = item("DEMO denies reports", END, LATER, id="new")
        self.assertEqual(self.assess(original, dispute)["kind"], "specific")
        later = self.assess(original, dispute, at=LATER)
        self.assertEqual((later["kind"], later["lead"]["classification"]), ("uncertain", "late_conflict"))

    def test_demo_uses_fictional_profiles_and_separates_late_discoveries(self):
        rows = opening_news_demo.examples()
        self.assertTrue(all(r["mode"] == "synthetic" and r["symbol"].startswith("DEMO_") for r in rows))
        self.assertNotIn("https://", json.dumps(rows))
        self.assertEqual([(r["news"]["original"]["kind"], r["news"]["later"]["kind"]) for r in rows],
                         [("routine", "specific"), ("recap", "recap"), ("incomplete", "after_move"),
                          ("specific", "specific")])


class SavedOpeningTests(TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "synthetic.sqlite"
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript(feeds.SCHEMA)
            db.execute("CREATE TABLE notices(key TEXT PRIMARY KEY, data TEXT NOT NULL)")
        self.opening = dict(windows={"first_15": window(), "since_open": window(LATER, LATER, published=LATER),
                                     "gap": window(START, LATER, START - timedelta(hours=18), LATER)})

    def save(self, record):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO catalyst_items VALUES (?,?,?,?,?,?)",
                       (record["id"], feeds.stamp(record["first_seen_at"]), feeds.stamp(record["published_at"]),
                        record["symbol"], "synthetic", json.dumps(record)))

    def test_per_window_evidence_and_later_correction_preserve_prices_and_ranks(self):
        self.save(item("DEMO wins an order", START + timedelta(minutes=1)))
        self.save(item("Company refutes reports", START + timedelta(minutes=1), LATER))
        before, original = self.path.read_bytes(), deepcopy(self.opening)
        with patch.object(feeds, "read_evidence", wraps=feeds.read_evidence) as read:
            out = news.annotate(self.opening, path=self.path, review_at=LATER)["windows"]
            self.assertEqual(read.call_count, 2)
        self.assertEqual(self.opening, original)
        self.assertEqual(self.path.read_bytes(), before)
        for key, w in out.items():
            for order in ("sector_top", "stock_top"):
                self.assertEqual([{k: v for k, v in r.items() if k != "news"} for r in w[order]],
                                 self.opening["windows"][key][order])
            self.assertEqual(w["sector_top"][0]["news"], w["stock_top"][1]["news"])
        fixed = out["first_15"]["sector_top"][0]["news"]
        self.assertEqual(fixed["original"]["kind"], "specific")
        self.assertEqual(fixed["later"]["kind"], "uncertain")
        self.assertEqual(out["since_open"]["sector_top"][0]["news"]["original"]["kind"], "uncertain")
        self.assertEqual(out["gap"]["sector_top"][0]["news"]["original"]["lead"]["timing"], "after_move")

    def test_recheck_does_not_backfill_an_earlier_receipt(self):
        self.save(item("DEMO wins an order", START, LATER))
        source = dict(windows={"first_15": window(published=LATER)})
        pinned = news.annotate(source, path=self.path, review_at=AT)["windows"]["first_15"]["sector_top"][0]["news"]
        self.assertIsNone(pinned["later"])
        self.assertIsNone(pinned["original"]["lead"])
        latest = news.annotate(source, path=self.path, review_at=LATER)["windows"]["first_15"]["sector_top"][0]["news"]
        self.assertEqual(latest["original"], pinned["original"])
        self.assertEqual(latest["later"]["kind"], "specific")
        self.assertEqual(latest["observed_at"], AT.isoformat())

    def test_timed_nse_notice_needs_published_status_and_period(self):
        record = dict(symbol="DEMO", title="Quarterly financial results filed", source="NSE financial results",
                      confirmed=True, period="2026-09-30", published_at=START.isoformat(), status="published",
                      source_url="https://nsearchives.nseindia.com/corporate/SYNTHETIC.xml", available_at=LATER.isoformat())
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO notices VALUES ('one',?)", (json.dumps(record),))
        w = news.annotate(self.opening, path=self.path, review_at=LATER)["windows"]["first_15"]
        entry = w["sector_top"][0]["news"]
        self.assertIsNone(entry["original"]["lead"])
        self.assertEqual(entry["later"]["lead"]["classification"], "earnings_release")

    def test_cache_failure_does_not_suppress_prices_and_preview_performs_no_reads(self):
        preview = dict(self.opening, preview=True)
        with patch.object(feeds, "read_evidence", side_effect=sqlite3.OperationalError) as read:
            self.assertIs(news.annotate(preview), preview)
            read.assert_not_called()
            rows = news.annotate(self.opening, path=self.path)["windows"]["first_15"]["sector_top"]
        self.assertEqual([r["symbol"] for r in rows], ["DEMO", "DEMO_B"])
        self.assertTrue(all(r["news"]["original"]["kind"] == "unavailable" for r in rows))

    def test_pinned_route_never_loads_a_future_version_without_a_later_review(self):
        self.save(item("Wins an order", START, LATER))
        snapshot = dict(freshness=None, as_of=AT.isoformat())
        with patch.object(live_scanner, "_read_charts", return_value=snapshot), \
             patch.object(live_scanner, "relative_view", return_value={}), \
             patch("backend.app.opening_moves.build", return_value=dict(windows={"first_15": window()})), \
             patch.object(news, "database", return_value=self.path):
            first = live_scanner.relative_moves(AT.isoformat())["opening"]
            late = live_scanner.relative_moves(AT.isoformat(), review_at=LATER.isoformat())["opening"]
        self.assertIsNone(first["windows"]["first_15"]["sector_top"][0]["news"]["later"])
        self.assertEqual(late["windows"]["first_15"]["sector_top"][0]["news"]["later"]["kind"], "specific")
