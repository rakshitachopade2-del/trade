"""Synthetic closing prices and fictional filings on dates from the pilot calendar."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from backend.app import earnings_runup as runup


def fixture(first="2026-01-16"):
    days = [d for d in runup.scheduled_days() if d < first][-22:]
    sessions = [dict(date=d, kind="regular", source_id="SYNTHETIC",
                     open_at=d+"T09:15:00+05:30", close_at=d+"T15:30:00+05:30") for d in days]
    prices = [dict(symbol="DEMO", session=d, source_id="SYNTHETIC", close=100 + i,
                   close_available_at=d+"T23:59:59+05:30") for i, d in enumerate(days)]
    coverage = {"symbol": "DEMO", "from": days[0], "to": first, "source_id": "SYNTHETIC"}
    return dict(sessions=sessions, prices=prices, actions=[], action_coverage=[coverage],
                sources=[dict(source_id="SYNTHETIC")])


def event(**kwargs):
    return {**dict(session_one="2026-01-16", symbol="DEMO", gap_pct=1, label="extended"), **kwargs}


class PriorDirectionTests(TestCase):
    def test_twenty_actual_intervals_exclude_holidays_and_future_prices(self):
        data = fixture()
        self.assertEqual(data["prices"][-1]["session"], "2026-01-14")
        data["prices"][0]["close"] = 999  # Too early to be included
        data["prices"].append(dict(data["prices"][-1], session="2026-01-16", close=1))
        for start, direction in ((120, "up"), (121, "flat"), (122, "down")):
            data["prices"][1]["close"] = start
            result = runup.summarize([event()], data)
            self.assertEqual(result["groups"][0]["prior"], direction)

    def test_no_substitution_for_missing_session_or_intermediate_close(self):
        for key, reason in (("sessions", "irregular_or_missing_session"),
                            ("prices", "missing_or_unavailable_close")):
            data = fixture()
            del data[key][8]
            self.assertEqual(runup.summarize([event()], data)["unknown"], {reason: 1})
        data = fixture("2024-04-01")
        self.assertEqual(runup.summarize([event(session_one="2024-04-01")], data)["unknown"],
                         {"short_calendar": 1})

    def test_unknowns_for_invalid_prices_sources_and_availability(self):
        for change in (dict(close=float("nan")), dict(close=0), dict(source_id="unknown"),
                       dict(close_available_at=None), dict(close_available_at="bad"),
                       dict(close_available_at="2026-01-14T15:29:59+05:30"),
                       dict(close_available_at="2026-01-16T09:15:00+05:30")):
            with self.subTest(change=change):
                data = fixture()
                data["prices"][-1].update(change)
                self.assertEqual(runup.summarize([event()], data)["unknown"], {"missing_or_unavailable_close": 1})

    def test_special_session_rejected_even_if_regular_in_input(self):
        data = fixture("2025-11-03")
        result = runup.summarize([event(session_one="2025-11-03")], data)
        self.assertEqual(result["unknown"], {"irregular_or_missing_session": 1})

    def test_action_checks_cover_whole_window_and_match_symbol(self):
        data = fixture()
        data["actions"] = [dict(symbol="OTHER", ex_date="2026-01-05")]
        self.assertEqual(runup.summarize([event()], data)["paired"], 1)
        data["actions"][0]["symbol"] = "DEMO"
        self.assertEqual(runup.summarize([event()], data)["unknown"], {"corporate_action": 1})
        data["action_coverage"][0]["to"] = "2026-01-13"
        self.assertEqual(runup.summarize([event()], data)["unknown"], {"action_coverage_unknown": 1})

    def test_gap_sides_small_gaps_and_unknowns_remain_separate_without_private_detail(self):
        events = [event(), event(label="small_gap", gap_pct=0.1),
                  event(label="fully_retraced", gap_pct=-1), event(label="unmeasured", session_one=None)]
        result = runup.summarize(events, fixture())
        self.assertEqual((result["filings"], result["paired"]), (4, 3))
        self.assertEqual(result["unknown"], {"unmeasured_first_session": 1})
        groups = {g["gap"]: g for g in result["groups"]}
        self.assertEqual(groups["down"]["fully_retraced"], 1)
        self.assertEqual(groups["small"]["small_gap"], 1)
        self.assertEqual(groups["up"]["extended"], 1)
        self.assertNotIn("DEMO", json.dumps(result))

    def test_changed_inputs_after_verification_cannot_enter_report(self):
        with TemporaryDirectory() as folder, patch.object(runup.gaps, "load_saved", return_value={"study_id": "old"}):
            for name in ("prices.json", "releases.json"):
                (Path(folder) / name).write_text('{"changed":true}')
            with self.assertRaisesRegex(ValueError, "Unexpected source"):
                runup.report(None, directory=Path(folder))
