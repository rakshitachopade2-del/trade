"""Fictional fixtures for event timing, cohort denominators and censoring."""

from datetime import date, timedelta
from unittest import TestCase

from backend.app.earnings_reaction import evaluate_reactions


class EarningsReactionTests(TestCase):
    def setUp(self):
        start = date(2025, 4, 3)  # Thursday. Artificial calendar without exchange holidays.
        self.days = [(start + timedelta(days=i)).isoformat() for i in range(23)
                     if (start + timedelta(days=i)).weekday() < 5]
        self.calendar = [{"date": day, "kind": "regular"} for day in self.days]
        self.prices = [{"symbol": symbol, "date": day, "open": 100, "close": 100, "source": "synthetic"}
                       for day in self.days for symbol in ("TEST", "NIFTY 50")]
        self.event = {"symbol": "TEST", "period_end": "2025-03-31", "released_at": "2025-04-04T16:00:00+05:30",
                      "source": "synthetic", "source_url": "synthetic-test-filing"}
        self.eligible = {("TEST", self.event["period_end"])}
        self.actions = []

    def run_study(self, cutoff="2025-04-26T00:00:00+05:30", **changes):
        args = dict(events=[self.event], prices=self.prices, calendar=self.calendar, actions=self.actions,
                    eligible=self.eligible, as_of=cutoff)
        return evaluate_reactions(**{**args, **changes})

    def row(self, cutoff="2025-04-26T00:00:00+05:30", **changes):
        return self.run_study(cutoff, **changes)["events"][0]

    def price(self, symbol, day):
        return next(row for row in self.prices if row["symbol"] == symbol and row["date"] == day)

    def test_release_session_uses_india_time_and_boundaries(self):
        for when, first in [
            ("2025-04-04T03:44:59Z", "2025-04-04"), ("2025-04-04T03:45:00Z", None),
            ("2025-04-04T15:29:59+05:30", None), ("2025-04-04T15:30:00+05:30", "2025-04-07"),
            ("2025-04-06T10:00:00+05:30", "2025-04-07")
        ]:
            with self.subTest(when=when):
                self.event["released_at"] = when
                e = self.row()
                self.assertEqual(e["session_one"], first)
                if first is None:
                    self.assertEqual(e["reason"], "in_session_release")
                    self.assertIsNone(e["opening_gap"])
                else:
                    self.assertEqual(e["status"], "complete")

    def test_signed_raw_and_benchmark_moves_open_drift_and_first_cumulative_threshold(self):
        self.price("TEST", "2025-04-07").update(open=98, close=102)
        self.price("NIFTY 50", "2025-04-07").update(open=99, close=101.5)
        self.price("TEST", "2025-04-08")["close"] = 97
        self.price("NIFTY 50", "2025-04-08")["close"] = 98
        report = self.run_study()
        e = report["events"][0]
        self.assertEqual(e["baseline_date"], "2025-04-04")
        self.assertEqual(e["opening_gap"], {"stock_pct": -2, "benchmark_pct": -1, "excess_pp": -1})
        self.assertEqual(e["first_passage"], {"status": "crossed", "day": 2})
        self.assertEqual(e["days"][0]["excess_pp"], 0.5)
        self.assertAlmostEqual(e["days"][0]["from_open_pct"], 100 * (102 / 98 - 1))
        self.assertEqual(e["days"][1]["stock_pct"], -3)
        self.assertEqual(e["source"], "synthetic")
        s = report["by_symbol"]["TEST"]
        self.assertEqual(s["first_passage"]["median_day_among_crossers"], 2)
        self.assertEqual(s["horizons"]["2"]["median_abs_excess_pp"], 1)
        self.assertEqual(s["horizons"]["2"]["median_stock_pct"], -3)
        self.assertEqual(s["horizons"]["2"]["negative_excess"], 1)

    def test_path_stops_at_first_missing_bar_and_keeps_earlier_cross(self):
        self.price("TEST", "2025-04-07")["close"] = 101
        self.prices.remove(self.price("NIFTY 50", "2025-04-09"))
        study = self.run_study()
        e = study["events"][0]
        self.assertEqual(e["status"], "partial")
        self.assertEqual(e["reason"], "benchmark_close_missing_price")
        self.assertEqual([d["day"] for d in e["days"] if d["status"] == "scored"], [1, 2])
        self.assertEqual(e["first_passage"], {"status": "crossed", "day": 1})
        self.assertEqual(study["by_symbol"]["TEST"]["horizons"]["5"]["n"], 0)
        self.assertIsNone(study["by_symbol"]["TEST"]["horizons"]["5"]["median_stock_pct"])

    def test_corporate_action_within_window_can_censor_crossing_or_entire_gap(self):
        self.actions.append({"symbol": "TEST", "ex_date": "2025-04-08"})
        self.price("TEST", "2025-04-08")["close"] = 50
        e = self.row()
        self.assertEqual(e["first_passage"], {"status": "censored", "day": None})
        self.assertEqual(e["days"][0]["stock_pct"], 0)
        self.assertEqual(e["days"][1]["reason"], "corporate_action_in_window")
        self.actions[0]["ex_date"] = "2025-04-05"  # Falls between the base and D1.
        self.assertIsNone(self.row()["opening_gap"])
        self.actions[0]["ex_date"] = "2025-04-04"  # Base close already follows the adjustment.
        self.assertEqual(self.row()["status"], "complete")

    def test_pre_open_and_future_archive_availability_are_honored(self):
        when = "2025-04-07T12:00:00+05:30"
        self.price("TEST", "2025-04-07")["close"] = 500
        e = self.row(when)
        self.assertIsNone(e["opening_gap"])  # Default availability for daily archives is end of day.
        for symbol in ("TEST", "NIFTY 50"):
            self.price(symbol, "2025-04-07").update(open_available_at="2025-04-07T09:16:00+05:30",
                                                     close_available_at="2025-04-07T09:16:00+05:30")
        e = self.row(when)
        self.assertIsNotNone(e["opening_gap"])
        self.assertIsNone(e["days"][0]["stock_pct"])  # Close cannot be known before 15:30.
        self.price("TEST", "2025-04-07")["close_available_at"] = "2025-04-08T10:00:00+05:30"
        e = self.row("2025-04-07T23:59:59+05:30")
        self.assertIsNone(e["days"][0]["stock_pct"])
        self.assertEqual(self.row("2025-04-08T10:00:00+05:30")["days"][0]["stock_pct"], 400)
        future = self.row("2025-04-04T15:59:59+05:30")
        self.assertIsNone(future["released_at"])
        self.assertNotIn("source_url", future)

    def test_special_unverified_and_missing_boundary(self):
        self.calendar[1]["kind"] = "special"  # Friday's session hours ambiguous.
        self.assertEqual(self.row()["reason"], "unsupported_release_session")
        self.event["released_at"] = "2025-04-06T10:00:00+05:30"
        self.assertEqual(self.row()["reason"], "unsupported_baseline_session")
        self.calendar[1]["kind"] = "regular"
        self.calendar.append({"date": "2025-04-12", "kind": "special"})
        e = self.row()
        self.assertEqual(e["days"][5]["reason"], "unsupported_session")
        self.assertEqual(self.row(calendar=self.days[2:])["reason"], "insufficient_calendar")

    def test_each_fixed_quarter_contributes_once_and_denominators_vary_with_coverage(self):
        untimed = {**self.event, "period_end": "2024-12-31", "released_at": None}
        study = self.run_study(events=[self.event, untimed])
        s = study["by_symbol"]["TEST"]
        self.assertEqual((s["events"], s["unscored"], s["complete"]), (2, 1, 1))
        self.assertEqual(s["horizons"]["10"]["flat"], 1)
        self.assertEqual(s["horizons"]["10"]["n"], 1)
        self.assertEqual((s["first_passage"]["censored"], s["first_passage"]["not_reached"]), (1, 1))
        self.assertIsNone(s["first_passage"]["median_day_among_crossers"])
        self.assertEqual(self.row(eligible={})["reason"], "dated_eligibility_not_verified")
        self.assertEqual(self.row(eligible={("TEST", "2025-03-31"): False})["reason"], "dated_eligibility_not_verified")
        with self.assertRaisesRegex(ValueError, "Duplicate earnings quarter"):
            self.run_study(events=[self.event, self.event])
        with self.assertRaisesRegex(ValueError, "timezone"):
            self.run_study("2025-04-07T12:00:00")
        with self.assertRaisesRegex(ValueError, "Conflicting daily prices"):
            self.run_study(prices=[*self.prices, {**self.prices[0], "close": 1}])
