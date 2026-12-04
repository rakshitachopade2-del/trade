import unittest
from datetime import timedelta

from backend.app.ideas import evidence as ev
from backend.tests.ideas_fixtures import DAY, at, daily_bars, intraday, notice, outlier, scan


class IndicatorTest(unittest.TestCase):
    def test_ema_atr_rsi_bollinger(self):
        self.assertEqual(ev.ema([1, 2, 3], 3), [2])
        self.assertEqual(ev.ema([1, 2], 3), [])
        bars = [{"high": 11, "low": 9, "close": 10}] * 15
        self.assertAlmostEqual(ev.wilder_atr(bars), 2.0)
        self.assertIsNone(ev.wilder_atr(bars[:14]))
        self.assertEqual(ev.cutler_rsi(list(range(20))), 100.0)
        self.assertEqual(ev.cutler_rsi([5] * 20), 50.0)
        band = ev.bollinger([10] * 20)
        self.assertEqual((band["lower"], band["middle"], band["upper"]), (10, 10, 10))


class DailyFeatureTest(unittest.TestCase):
    def test_uptrend_levels_and_sources(self):
        features = ev.daily_features(daily_bars(), DAY, "Fictional daily")
        self.assertEqual(features["trend"]["value"], "up")
        self.assertAlmostEqual(features["atr14"]["value"], 2.0)
        self.assertEqual(features["previous_close"]["value"], 100 + 0.5 * 59)
        self.assertEqual(features["swing20"]["value"]["high"], 100 + 0.5 * 59 + 1)
        self.assertEqual(features["avg_volume20"]["value"], 1_000_000)
        for item in features.values():
            self.assertEqual(item["source"], "Fictional daily")
            self.assertTrue(item["as_of"].startswith("2026-12-03T15:31"))

    def test_only_bars_before_the_session_count(self):
        future = daily_bars(day=DAY + timedelta(days=7))  # Includes sessions on and after DAY.
        features = ev.daily_features(future, DAY, "Fictional daily")
        self.assertLess(features["sessions"]["value"], 60)
        self.assertTrue(all(b["date"] < DAY for b in future[:features["sessions"]["value"]]))

    def test_short_history_stays_unknown(self):
        features = ev.daily_features(daily_bars(count=10), DAY, "Fictional daily")
        self.assertIsNone(features["atr14"]["value"])
        self.assertIn("Needs 15", features["atr14"]["note"])
        self.assertIsNone(features["trend"]["value"])
        self.assertEqual(ev.daily_features([], DAY, "x")["atr14"]["note"], "No completed daily bars before this session.")

    def test_incomplete_intraday_sessions_are_not_daily_bars(self):
        rows = [(b["bar_start"], b["bar_end"], b["open"], b["high"], b["low"], b["close"], b["volume"], b["available_at"])
                for b in intraday([100.0] * 72)]
        self.assertEqual(len(ev.sessions_from_intraday(rows, lambda d: 72)), 1)
        self.assertEqual(ev.sessions_from_intraday(rows[:-1], lambda d: 72), [])


class IntradayFeatureTest(unittest.TestCase):
    def test_features_use_only_bars_available_by_the_cutoff(self):
        daily = ev.daily_features(daily_bars(), DAY, "d")
        bars = intraday([130.0 + i * 0.1 for i in range(24)] + [999.0])  # A future extreme after the cutoff.
        cutoff = at(11, 15)
        # The 11:15 bar was available at 11:15:40: unknown at the bar cutoff, known at the 11:16 scan.
        early = ev.intraday_features(bars, cutoff, daily, "fictional 5m")
        self.assertAlmostEqual(early["last_price"]["value"], 130.0 + 22 * 0.1, places=6)
        features = ev.intraday_features(bars, cutoff, daily, "fictional 5m", observed=at(11, 16))
        self.assertAlmostEqual(features["last_price"]["value"], 130.0 + 23 * 0.1, places=6)
        self.assertLess(features["session_high"]["value"], 999)
        self.assertAlmostEqual(features["day_move_atr"]["value"], (132.3 - 129.5) / 2.0, places=6)
        self.assertEqual(features["opening_range"]["value"]["low"], 129.9)
        self.assertIsNotNone(features["volume_vs_avg20"]["value"])
        self.assertIn("Proxy", features["volume_vs_avg20"]["method"])

    def test_no_bars_reads_unknown(self):
        daily = ev.daily_features(daily_bars(), DAY, "d")
        self.assertIsNone(ev.intraday_features([], at(10, 0), daily, "x")["last_price"]["value"])


class ContextTest(unittest.TestCase):
    def test_results_events_ban_and_news(self):
        cutoff = at(10, 0)
        notices = [notice("AAA", "published", "2026-11-20", "2026-11-20T16:00:00+05:30"),
                   notice("AAA", "scheduled", "2026-12-07", "2026-11-30T09:00:00+05:30"),
                   notice("AAA", "published", "2026-12-04", "2026-12-04T10:30:00+05:30")]  # Not yet known.
        self.assertEqual(ev.results_context(notices, "AAA", cutoff)["value"]["event_date"], "2026-11-20")
        self.assertIsNone(ev.results_context(notices, "BBB", cutoff)["value"])
        events = ev.upcoming_events(notices, {"2026-12-08": {"AAA"}}, "AAA", cutoff, ["2026-12-07", "2026-12-08"])
        self.assertEqual(events["value"]["results_meetings"], ["2026-12-07"])
        self.assertEqual(events["value"]["ex_dates"], ["2026-12-08"])
        ban = {"symbols": ev.parse_ban_list("Securities in Ban For Trade Date 04-DEC-2026:\n1,AAA\n"),
               "as_of": cutoff.isoformat(), "source": "fictional"}
        self.assertTrue(ev.ban_status(ban, "AAA")["value"])
        self.assertFalse(ev.ban_status(ban, "BBB")["value"])
        self.assertIsNone(ev.ban_status(None, "AAA")["value"])
        self.assertEqual(ev.news_context(outlier("AAA", 3))["value"]["kind"], "no_match")
        self.assertIsNone(ev.news_context({})["value"])

    def test_pack_lists_every_source(self):
        cutoff = at(11, 15)
        daily = ev.daily_features(daily_bars(), DAY, "Fictional daily")
        intra = ev.intraday_features(intraday([130.0] * 24), cutoff, daily, "Fictional 5m")
        candidate = {"symbol": "AAA", "setup": "A_no_news_fade", "rule_direction": "short", "checks": {},
                     "unknown_checks": [], "time_stop_sessions": 3}
        pack = ev.build_pack(candidate, cutoff=cutoff, daily=daily, intraday=intra,
                             results=ev.results_context([], "AAA", cutoff), news=ev.news_context(outlier("AAA", 3)),
                             events=ev.upcoming_events([], {}, "AAA", cutoff, []), ban=ev.ban_status(None, "AAA"),
                             market=ev.market_context(scan(cutoff)), peers=ev.unknown("no sectors"))
        sources = {s for s, _ in pack["inputs"]}
        self.assertTrue({"Fictional daily", "Fictional 5m", "Fictional index feed"} <= sources)
        for item in ev.walk(pack):
            self.assertIn("source", item)
            self.assertIn("as_of", item)


if __name__ == "__main__":
    unittest.main()
