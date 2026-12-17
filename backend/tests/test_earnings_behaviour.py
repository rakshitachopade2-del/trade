"""Fictional quarterly reactions and a temporary, offline study bundle."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from backend.app import earnings_behaviour as behaviour
from backend.app import earnings_reaction_store as store


def event(gap=1, change=0.5, *, symbol="DEMO", period="2025-03-31"):
    end = gap + change * (1 + gap / 100)
    return dict(symbol=symbol, period_end=period, opening_gap=dict(stock_pct=gap),
                days=[dict(day=1, status="scored", from_open_pct=change, stock_pct=end)])


class EarningsBehaviourTests(TestCase):
    def test_gap_and_intraday_thresholds_in_both_directions(self):
        for sign in (1, -1):
            for gap, change, expected in (
                (0.2499, -2, "small_gap"),
                (0.25, 0.25, "extended"),
                (1, 0.2499, "little_change"),
                (1, -0.2499, "little_change"),
                (1, -0.25, "partial_retracement"),
                (1, -2, "fully_retraced"),
            ):
                with self.subTest(sign=sign, gap=gap, change=change):
                    self.assertEqual(behaviour.classify(event(sign * gap, sign * change)), expected)

    def test_return_to_baseline_counts_even_if_intraday_change_is_small(self):
        for gap in (0.25, -0.25):
            row = event(gap, -gap / (1 + gap / 100))
            row["days"][0]["stock_pct"] = 0
            self.assertEqual(behaviour.classify(row), "fully_retraced")

    def test_missing_or_unscored_first_day_cannot_be_replaced_by_another_close(self):
        row = event()
        later = dict(row["days"][0], day=2)
        for days in ([], [later], [dict(later, day=1, status="unscored"), later]):
            self.assertEqual(behaviour.classify(dict(row, days=days)), "unmeasured")
        earlier = event(1, -2)["days"][0]
        self.assertEqual(behaviour.classify(dict(row, days=[later, earlier])), "fully_retraced")
        self.assertEqual(behaviour.classify(dict(row, opening_gap=None)), "unmeasured")

    def test_incomplete_or_invalid_percentages_are_unknown(self):
        for value in (None, float("inf"), float("nan"), False, "0.5"):
            for field in ("gap", "from_open_pct", "stock_pct"):
                with self.subTest(value=value, field=field):
                    row = event()
                    if field == "gap":
                        row["opening_gap"]["stock_pct"] = value
                    else:
                        row["days"][0][field] = value
                    self.assertEqual(behaviour.classify(row), "unmeasured")

    def test_unmeasured_releases_stay_in_each_company_denominator(self):
        missing = dict(event(period="2025-06-30"), days=[])
        result = behaviour.summarize([event(), missing, event(0, symbol="DEMO_OTHER")])
        self.assertEqual(result["DEMO"], dict(releases=2, measured=1, unmeasured=1, extended=1,
                                              small_gap=0, partial_retracement=0, fully_retraced=0,
                                              little_change=0))
        self.assertEqual(result["DEMO_OTHER"]["small_gap"], 1)
        self.assertEqual(result["DEMO_OTHER"]["measured"], 1)


class SavedEarningsBehaviourTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.database = self.directory / "fictional.sqlite3"
        self.filings = {"source": "SYNTHETIC", "releases": 2}
        self.market = {"source": "SYNTHETIC", "close": 101}
        (self.directory / "releases.json").write_text(json.dumps(self.filings))
        (self.directory / "prices.json").write_text(json.dumps(self.market))
        release_id, market_id = store.digest(self.filings), store.digest(self.market)
        rule = store.reaction.RULE_VERSION
        run_id = store.digest([store.STUDY, rule, store.AS_OF, release_id, market_id])
        self.as_of = datetime.fromisoformat(store.AS_OF)
        self.saved_at = self.as_of + timedelta(days=2)
        expected = dict(rule_version=rule, as_of=store.AS_OF, by_symbol={"DEMO": {"events": 2}},
                        events=[event(), event(-1, 0.3, period="2025-06-30")])
        self.saved = dict(deepcopy(expected), study=store.STUDY, id=run_id, saved_at=self.saved_at.isoformat(),
                          release_input=release_id, market_input=market_id)
        self.saved["events"].reverse()  # SQLite can return the releases in a different order.
        load = patch.object(store, "load_study", return_value=self.saved)
        score = patch.object(store, "score", return_value=expected)
        self.load, self.score = load.start(), score.start()
        self.addCleanup(load.stop)
        self.addCleanup(score.stop)

    def report(self, cutoff):
        return behaviour.load_saved(cutoff, directory=self.directory, database=self.database)

    def test_available_at_exact_save_time_with_verified_provenance(self):
        result = self.report(self.saved_at.astimezone(timezone.utc))
        self.assertNotIn("events", result)
        self.load.assert_called_once_with(self.database)
        self.score.assert_called_once_with(self.filings, self.market, store.AS_OF)
        self.assertEqual(result["cutoff"], self.saved_at.isoformat())
        self.assertEqual(result["saved_at"], self.saved["saved_at"])
        self.assertEqual(result["study_as_of"], store.AS_OF)
        self.assertEqual(result["study_id"], self.saved["id"])
        self.assertEqual(result["study_rule"], store.reaction.RULE_VERSION)
        self.assertEqual((result["rule"], result["threshold_pct"]), (behaviour.RULE, 0.25))
        self.assertEqual(result["by_symbol"]["DEMO"]["extended"], 1)
        self.assertEqual(result["by_symbol"]["DEMO"]["partial_retracement"], 1)

    def test_private_detail_is_opt_in_and_excludes_underlying_study_fields(self):
        for study in (self.saved, self.score.return_value):
            for row in study["events"]:
                row.update(released_at=None, session_one=None, fundamentals=["SYNTHETIC"])
                if row["period_end"] == "2025-06-30":
                    row.update(days=[], opening_gap=None, reason="in_session_release")
        report = behaviour.load_saved(self.saved_at, directory=self.directory, database=self.database,
                                      include_events=True)
        self.assertEqual(len(report["events"]), 2)
        skipped, observed = report["events"]
        self.assertEqual(skipped["reason"], "in_session_release")
        self.assertIsNone(skipped["gap_pct"])
        self.assertIsNone(skipped["from_open_pct"])
        self.assertIsNone(skipped["close_pct"])
        self.assertNotIn("fundamentals", observed)
        self.assertEqual((observed["gap_pct"], observed["from_open_pct"]), (1, 0.5))

    def test_neither_cutoff_can_be_bypassed(self):
        tick = timedelta(microseconds=1)
        for saved, cutoff in ((self.saved_at, self.saved_at - tick),
                              (self.as_of - tick, self.as_of - tick),
                              (self.saved_at, self.saved_at.replace(tzinfo=None))):
            self.saved["saved_at"] = saved.isoformat()
            with self.subTest(cutoff=cutoff), self.assertRaisesRegex(ValueError, "No completed"):
                self.report(cutoff)
        self.load.return_value = None
        with self.assertRaisesRegex(ValueError, "No completed"):
            self.report(self.saved_at)
        self.score.assert_not_called()

    def test_changed_inputs_or_study_id_fail_before_scoring(self):
        for filename in ("releases.json", "prices.json"):
            path = self.directory / filename
            original = path.read_bytes()
            path.write_text('{"source":"SYNTHETIC replacement"}')
            with self.subTest(filename=filename), self.assertRaisesRegex(ValueError, "inputs differ"):
                self.report(self.saved_at)
            path.write_bytes(original)
        self.saved["id"] = "different"
        with self.assertRaisesRegex(ValueError, "inputs differ"):
            self.report(self.saved_at)
        self.score.assert_not_called()

    def test_changed_summary_or_event_fails_even_with_matching_input_hashes(self):
        for section in ("by_symbol", "events"):
            changed = deepcopy(self.saved)
            if section == "by_symbol":
                changed[section]["DEMO"]["events"] += 1
            else:
                changed[section][0]["days"][0]["stock_pct"] = 0
            self.load.return_value = changed
            with self.subTest(section=section), self.assertRaisesRegex(ValueError, "could not be reproduced"):
                self.report(self.saved_at)
