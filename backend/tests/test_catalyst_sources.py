"""Synthetic RSS fixtures verify receipt clocks, issuer attribution and cache behavior."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from xml.etree.ElementTree import Element, SubElement, tostring

from backend.app import catalyst_sources as source
from backend.app.loader import IST


class CatalystSourceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "earnings" / "test.sqlite3"
        self.now = datetime(2026, 11, 30, 10, 0, tzinfo=IST)
        self.published = self.now - timedelta(hours=1)
        self.names = {"EXAMPLE": "Example Bank Limited", "LUPIN": "Lupin Limited",
                      "EXAMCHLD": "Example Bank Insurance Limited"}
        self.master = {"names": self.names, "eligible": ["EXAMPLE", "LUPIN"], "contract_date": "2026-11-30",
                       "contract_url": "https://example.invalid/synthetic-contracts"}
        self.press = source.FEEDS[2]
        self.exchange = source.FEEDS[0]
        self.headline = "Example Bank announces acquisition"
        self.title_override = None
        self.fail = set()
        self.calls = []
        self.clock = lambda: self.now
        self.roster = patch.object(source, "roster", return_value=self.master).start()
        self.addCleanup(patch.stopall)

    def item(self, feed, title, slug="news", published=None, url=None):
        return (title, "Synthetic feed snippet", url if url is not None else f"https://{feed.item_hosts[0]}/corporate/{slug}",
                (published or self.published).strftime("%a, %d %b %Y %H:%M:%S %z"))

    def xml(self, feed, rows):
        channel = SubElement(root := Element("rss"), "channel")
        SubElement(channel, "title").text = self.title_override or feed.channel
        SubElement(channel, "lastBuildDate").text = self.now.strftime("%a, %d %b %Y %H:%M:%S %z")
        for values in rows:
            item = SubElement(channel, "item")
            for tag, value in zip(("title", "description", "link", "pubDate"), values):
                SubElement(item, tag).text = value
        return tostring(root)

    def fetch(self, url):
        self.calls.append(url)
        if url in self.fail:
            raise OSError("synthetic outage")
        feed = next(f for f in source.FEEDS if f.url == url)
        if feed == self.press:
            return self.xml(feed, [self.item(feed, self.headline), self.item(feed, "Example Bank Insurance wins deal", "child"),
                                   self.item(feed, "Lupin and Example Bank in focus", "multiple")])
        return self.xml(feed, [self.item(feed, "Example Bank Limited" if feed == self.exchange else "Generic report")])

    def capture(self):
        return source.capture(self.db, fetch=self.fetch, clock=self.clock)

    def read(self, when=None):
        return source.read_evidence(["EXAMPLE", "LUPIN"], since=self.published, as_of=when or self.now, path=self.db)

    def test_offline_read_and_persistent_per_source_ttl(self):
        self.assertFalse(self.db.exists())
        self.assertEqual({c["status"] for c in self.read()[1]}, {"unchecked"})
        self.assertFalse(self.db.exists())
        checks = self.capture()
        self.assertEqual({c["status"] for c in checks}, {"ok"})
        self.assertEqual(len(self.read()[0]["EXAMPLE"]), 2)
        self.assertFalse(self.read()[0]["LUPIN"])
        expected = self.read()[0]["EXAMPLE"]
        self.now += timedelta(minutes=1)
        self.capture()
        self.assertEqual(len(self.calls), len(source.FEEDS))
        self.now += source.POLL_INTERVAL
        self.capture()
        self.assertEqual(len(self.calls), len(source.FEEDS) * 2)
        self.assertEqual(expected, self.read()[0]["EXAMPLE"])
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM catalyst_items").fetchone()[0], 2)

    def test_receipt_version_history_and_retraction_of_attribution(self):
        original = self.now
        self.capture()
        self.assertFalse(self.read(original - timedelta(seconds=1))[0]["EXAMPLE"])
        self.assertEqual({c["status"] for c in self.read(original - timedelta(seconds=1))[1]}, {"unchecked"})
        old = next(i for i in self.read()[0]["EXAMPLE"] if i["source"] == self.press.key)
        self.headline = "Example Bank revises acquisition"
        self.now += source.POLL_INTERVAL
        self.capture()
        updated = next(i for i in self.read()[0]["EXAMPLE"] if i["source"] == self.press.key)
        self.assertEqual(old["id"], updated["id"])
        self.assertNotEqual(old["content_hash"], updated["content_hash"])
        self.assertEqual(old["published_at"], updated["published_at"])
        self.assertGreater(updated["first_seen_at"], old["first_seen_at"])
        self.assertEqual(next(i for i in self.read(original)[0]["EXAMPLE"] if i["source"] == self.press.key), old)
        self.headline = "Industry groups revise proposal"
        self.now += source.POLL_INTERVAL
        self.capture()
        self.assertEqual([i["source"] for i in self.read()[0]["EXAMPLE"]], [self.exchange.key])

    def test_parent_watchlist_and_roundup_language(self):
        issuers = source.Issuers(self.master)
        for title, snippet in [
            ("Stocks to watch today: Example Bank", ""),
            ("Example Bank Securities issues research note", ""),
            ("Example Bank expands programme", "Example Bank Insurance will operate it."),
            ("Market wrap: Lupin shares move higher", ""),
            ("Stock Market Today: Sensex rises, Lupin and other stocks rally", ""),
        ]:
            with self.subTest(title=title):
                self.assertIsNone(issuers.match(title, snippet, False))
        self.assertEqual(issuers.match("Example Bank shares rally sharply", "", False), "EXAMPLE")

    def test_official_quarter_and_modified_receipt_are_point_in_time(self):
        feed = source.FEEDS[1]
        attachment = "https://nsearchives.nseindia.com/corporate/xbrl/synthetic.xml"
        original = self.now
        downloads = []

        def fetch(url):
            if url == feed.url:
                return self.xml(feed, [self.item(feed, "Example Bank Limited", url=attachment)])
            if url == attachment:
                downloads.append(url)
                self.now += timedelta(seconds=1)
                return (b"<x><symbol>EXAMPLE</symbol><TypeOfReportingPeriod>Quarterly</TypeOfReportingPeriod>"
                        b"<dateOfEndOfReportingPeriod>2026-09-30</dateOfEndOfReportingPeriod></x>")
            return self.fetch(url)
        source.capture(self.db, fetch=fetch, clock=self.clock)
        self.assertFalse(any(i["source"] == feed.key for i in self.read(original)[0]["EXAMPLE"]))
        confirmed = next(i for i in self.read()[0]["EXAMPLE"] if i["source"] == feed.key)
        self.assertTrue(confirmed["attachment"]["quarterly_verified"])
        self.assertIn("2026-09-30", confirmed["summary"])
        self.assertEqual(confirmed["first_seen_at"], source.stamp(self.now))
        self.now += source.POLL_INTERVAL
        source.capture(self.db, fetch=fetch, clock=self.clock)
        self.assertEqual(downloads, [attachment])
        early = self.published - timedelta(seconds=1)
        by_symbol, checks = source.read_evidence(["EXAMPLE"], since=early, as_of=self.now,
                                                 published_through=early, path=self.db)
        self.assertEqual(by_symbol["EXAMPLE"], [])
        self.assertEqual({row["status"] for row in checks}, {"ok"})

    def test_failure_staleness_and_missing_match_counts(self):
        first = self.now
        self.capture()
        self.fail.add(self.press.url)
        self.now += source.POLL_INTERVAL
        checks = {row["source"]: row for row in self.capture()}
        self.assertEqual(checks[self.press.key]["status"], "failed")
        self.assertEqual(checks[source.FEEDS[-1].key]["matched_count"], 0)
        self.assertEqual(checks[self.exchange.key]["oldest_published_at"], source.stamp(self.published))
        self.assertEqual(len(self.read()[0]["EXAMPLE"]), 2)
        self.assertEqual({c["status"] for c in self.read(first)[1]}, {"ok"})
        self.now += source.MAX_POLL_AGE + timedelta(seconds=1)
        self.assertEqual({c["status"] for c in self.read()[1]}, {"stale", "failed"})

    def test_quarantine_invalid_dates_links_and_channel(self):
        feed = self.exchange
        rows = [self.item(feed, "Example Bank Limited", url="https://www.nseindia.com/companies-listing/overview"),
                self.item(feed, "Example Bank Limited", published=self.now + timedelta(hours=1)),
                self.item(feed, "Unknown issuer in the summary only", "other")]
        items, c = source.parse_feed(self.xml(feed, rows), feed, self.now, source.Issuers(self.master))
        self.assertEqual(c["status"], "partial")
        self.assertEqual(c["matched_count"], 0)
        self.assertFalse(any(x["symbol"] for x in items))
        self.title_override = "wrong channel"
        with self.assertRaisesRegex(ValueError, "channel"):
            source.parse_feed(self.xml(feed, rows), feed, self.now, source.Issuers(self.master))

    def test_dated_roster_cache_uses_names_and_source_once(self):
        patch.stopall()
        path = self.db
        root = source.exchange_brief.connect(path)
        self.addCleanup(root.close)
        root.executescript(source.SCHEMA)
        with patch.object(source.nse, "latest_contracts", return_value=({"EXAMPLE"}, self.now.date(), "contracts")) as contracts:
            calls = []
            def fetch(url):
                calls.append(url)
                return b"SYMBOL,NAME OF COMPANY\nEXAMPLE,Example Bank Limited\n"
            first = source.roster(root, self.now, self.clock, fetch)
            self.assertEqual(source.roster(root, self.now, self.clock, fetch), first)
            self.assertEqual(calls, [source.nse.EQUITIES])
            contracts.assert_called_once()
        self.assertEqual(first["observed_at"], source.stamp(self.now))
        self.assertEqual(json.loads(root.execute("SELECT data FROM catalyst_rosters").fetchone()[0])["names"]["EXAMPLE"],
                         "Example Bank Limited")
