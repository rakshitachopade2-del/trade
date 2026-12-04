import unittest
from datetime import date

from backend.app.ideas import candidates as picks
from backend.app.ideas import evidence as ev
from backend.tests.ideas_fixtures import DAY, at, daily_bars, intraday, level_row, notice, outlier, scan

CUTOFF = at(11, 0)


def features(bars, closes):
    daily = ev.daily_features(bars, DAY, "fictional daily")
    return daily, ev.intraday_features(intraday(closes), CUTOFF, daily, "fictional 5m", observed=at(11, 1))


class SetupATest(unittest.TestCase):
    def setUp(self):
        # ATR 2.0, previous close 129.5. A close at 134.0 is +2.25 ATR.
        self.daily, self.spike = features(daily_bars(), [129.5 + 0.2 * i for i in range(20)] + [134.0])

    def select(self, row, intra=None):
        return picks.select(scan(CUTOFF, outliers=[row]), daily={"AAA": self.daily},
                            intraday={"AAA": intra or self.spike}, daily_bars={}, notices=[], cutoff=CUTOFF)

    def test_extreme_quiet_move_is_a_fade_with_unknown_sector_checks(self):
        found, excluded = self.select(outlier("AAA", 2.5))
        self.assertEqual(excluded, [])
        [c] = found
        self.assertEqual((c["setup"], c["rule_direction"], c["time_stop_sessions"]), ("A_no_news_fade", "short", 3))
        self.assertAlmostEqual(c["checks"]["day_move_atr"], 2.25)
        self.assertEqual(len(c["unknown_checks"]), 2)
        self.assertIn("sector", c["unknown_checks"][0])

    def test_each_failed_criterion_excludes_with_a_reason(self):
        _, small = features(daily_bars(), [129.5] * 20 + [131.0])
        cases = [(outlier("AAA", 2.5), small, "below 2.0 ATR"),
                 (outlier("AAA", 1.5), None, "below 2.0 pp"),
                 (outlier("AAA", 2.5, news_kind="specific"), None, "specific"),
                 (outlier("AAA", 2.5, coverage="unavailable"), None, "unavailable coverage")]
        for row, intra, reason in cases:
            with self.subTest(reason=reason):
                found, [excluded] = self.select(row, intra)
                self.assertEqual(found, [])
                self.assertIn(reason, excluded["reason"])

    def test_unknown_atr_is_not_a_pass(self):
        daily, intra = features(daily_bars(count=10), [100.0] * 21 + [140.0])
        found, [excluded] = picks.select(scan(CUTOFF, outliers=[outlier("AAA", 5)]), daily={"AAA": daily},
                                         intraday={"AAA": intra}, daily_bars={}, notices=[], cutoff=CUTOFF)
        self.assertEqual(found, [])
        self.assertIn("ATR", excluded["reason"])


class SetupBTest(unittest.TestCase):
    def bars_with_reaction(self, move):
        bars = daily_bars()
        reaction = next(i for i, b in enumerate(bars) if b["date"] == date(2026, 11, 30))
        for b in bars[reaction:]:
            for k in ("open", "high", "low", "close"):
                b[k] += move
        return bars

    def run_b(self, bars, available="2026-11-27T16:30:00+05:30"):
        daily = ev.daily_features(bars, DAY, "fictional daily")
        notices = [notice("AAA", "published", "2026-11-27", available)]
        return picks.select(scan(CUTOFF, symbols=("AAA",)), daily={"AAA": daily}, intraday={"AAA": {}},
                            daily_bars={"AAA": bars}, notices=notices, cutoff=CUTOFF)

    def test_filing_with_a_large_first_session_reaction(self):
        [c], _ = self.run_b(self.bars_with_reaction(-6.0))  # Reaction -5.5 on an ATR near 2.5.
        self.assertEqual((c["setup"], c["rule_direction"]), ("B_results_drift", "short"))
        self.assertEqual(c["checks"]["first_session"], "2026-11-30")
        self.assertLessEqual(c["checks"]["reaction_atr"], -1.5)
        self.assertIn("surprise", c["unknown_checks"][0])

    def test_small_reaction_and_old_filing_are_excluded(self):
        _, [small] = self.run_b(daily_bars())
        self.assertIn("below 1.5 ATR", small["reason"])
        _, [old] = self.run_b(daily_bars(), available="2026-10-01T16:30:00+05:30")
        self.assertIn("last 10", old["reason"])


class SetupCTest(unittest.TestCase):
    def test_pullback_to_support_in_an_uptrend(self):
        # Falling then one uptick: RSI low and turning up.
        closes = [130 - 0.5 * i for i in range(20)] + [120.6]
        daily, intra = features(daily_bars(), closes)
        found, excluded = picks.select(scan(CUTOFF, ranked=[level_row("AAA", "support", 120.0)]),
                                       daily={"AAA": daily}, intraday={"AAA": intra}, daily_bars={}, notices=[],
                                       cutoff=CUTOFF)
        [c] = found
        self.assertEqual((c["setup"], c["rule_direction"], c["level"]), ("C_trend_pullback", "long", 120.0))
        self.assertIn("nifty_against", c["unknown_checks"][0])

    def test_trend_against_the_level_is_excluded(self):
        closes = [130 - 0.5 * i for i in range(20)] + [120.6]
        daily, intra = features(daily_bars(), closes)
        _, [excluded] = picks.select(scan(CUTOFF, ranked=[level_row("AAA", "resistance", 140.0)]),
                                     daily={"AAA": daily}, intraday={"AAA": intra}, daily_bars={}, notices=[],
                                     cutoff=CUTOFF)
        self.assertIn("needs down", excluded["reason"])

    def test_nifty_against_the_trade_excludes(self):
        closes = [130 - 0.5 * i for i in range(20)] + [120.6]
        daily, intra = features(daily_bars(), closes)
        found, [excluded] = picks.select(scan(CUTOFF, ranked=[level_row("AAA", "support", 120.0)]),
                                         daily={"AAA": daily}, intraday={"AAA": intra}, daily_bars={}, notices=[],
                                         cutoff=CUTOFF, nifty_day_pct=-0.9)
        self.assertEqual(found, [])
        self.assertIn("against the trade", excluded["reason"])


if __name__ == "__main__":
    unittest.main()
