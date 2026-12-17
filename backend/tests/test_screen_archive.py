"""Isolated fictional bar prefixes for the private retrospective screen replay."""

from dataclasses import replace
from contextlib import redirect_stdout
from datetime import datetime, timedelta
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from backend.app import chart_trial, screen_archive as replay
from backend.app.loader import IST
from backend.app.models import Bar, Eligibility


OPEN = datetime(2026, 1, 8, 9, 15, tzinfo=IST)
PRIOR = OPEN - timedelta(days=1)
STEP = chart_trial.STEP
SESSIONS = [(PRIOR.date(), "regular"), (OPEN.date(), "regular")]


def synthetic(day, i, opening, closing):
    start = day + STEP * i
    return Bar("TEST", start, start + STEP, start + STEP + chart_trial.LAG, opening,
               max(110, opening, closing), min(90, opening, closing), closing, 50, "Synthetic")


def index():
    bars = [synthetic(PRIOR, i, 100, 100) for i in range(75)]
    bars += [synthetic(OPEN, i, 100 - i, 94 - i) for i in range(4)]
    return {(bar.symbol, bar.bar_start): bar for bar in bars}


def blind(prices, count, *, available=OPEN, ex=False):
    eligibility = Eligibility("TEST", "eligible", OPEN, None, available, "Synthetic")
    actions = [("TEST", OPEN.date(), PRIOR.date(), "Synthetic")] if ex else []
    return chart_trial.rank_scan(prices, [eligibility], actions, PRIOR.date(),
                                 OPEN + STEP * count, ("TEST",))


class RetrospectiveTests(unittest.TestCase):
    def test_temporal_eligibility_ex_dates_and_repetition(self):
        prices = index()
        for earlier in (blind(prices, 1, available=OPEN + 2 * STEP), blind(prices, 1, ex=True)):
            self.assertEqual(replay.freeze_picks([earlier], prices, SESSIONS), [])
        frozen = replay.freeze_picks([blind(prices, i) for i in range(1, 5)], prices, SESSIONS)
        levels = [p for p in frozen if p["method"] == "levels"]
        self.assertEqual([(p["period"], p["close"]) for p in levels], [("opening", 94), ("next", 91)])
        self.assertTrue(all(p["method"] not in replay.SKIPPED for p in frozen))
        self.assertNotIn("gross", frozen[0])

    def test_future_prices_do_not_enter_an_earlier_scan_and_late_inputs_fail_closed(self):
        prices = index()
        scans = [blind(prices, 1)]
        frozen = replay.freeze_picks(scans, prices, SESSIONS)
        prices["TEST", OPEN + STEP] = synthetic(OPEN, 1, 400, 800)
        self.assertEqual(frozen, replay.freeze_picks(scans, prices, SESSIONS))
        prices["TEST", OPEN] = replace(prices["TEST", OPEN], available_at=OPEN + 2 * STEP)
        with self.assertRaisesRegex(ValueError, "complete price prefix"):
            replay.freeze_picks(scans, prices, SESSIONS)

    def test_review_delay_costs_and_missing_candles(self):
        prices = index()
        pick = replay.freeze_picks([blind(prices, 1)], prices, SESSIONS)[0]
        for i in range(2, 8):
            b = synthetic(OPEN, i, 100, 101)
            prices[b.symbol, b.bar_start] = b
        positive = replay.score(dict(pick, direction="long"), prices)
        self.assertEqual(positive["entry_at"], (OPEN + 2 * STEP).isoformat())
        self.assertEqual(positive["exit_at"], (OPEN + 8 * STEP).isoformat())
        self.assertEqual(positive["gross"], 1)
        self.assertEqual(replay.score(dict(pick, direction="short"), prices)["gross"], -1)
        summary = replay.summarize([positive])[0]["methods"]
        self.assertFalse(any(r["method"] in replay.SKIPPED for r in summary))
        metric, = [r for r in summary if r["scored"]]
        self.assertEqual((metric["mean_net_5bp_pct"], metric["mean_net_10bp_pct"]), (0.95, 0.9))
        del prices["TEST", OPEN + 3 * STEP]
        self.assertEqual(replay.score(pick, prices)["status"], "missing")
        late = dict(pick, scan_as_of=OPEN.replace(hour=15).isoformat())
        self.assertEqual(replay.score(late, prices)["status"], "ineligible")

    def test_reject_archive_changed_since_earlier_study(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        for name in replay.shortlist_holdout.INPUTS:
            (root / name).write_text("fictional")
        earlier = dict(inputs=replay.methods_holdout.inputs_key(root), scans=[], blind_sha256=replay.blind_digest([]))
        (root / replay.shortlist_holdout.BLIND_FILE).write_text(json.dumps(earlier))
        (root / "membership_ex_dates.csv").write_text("changed")
        with self.assertRaisesRegex(ValueError, "earlier frozen study"):
            replay.verified_hashes(root, "december")

    def test_desk_reads_only_matching_frozen_results_and_rechecks_changed_files(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(replay, "ROOT", root))
        self.assertIsNone(replay.summary_for_desk())

        def fake_archive(directory, period):
            start, end = replay.PERIODS[period]
            cutoff = datetime.combine(start, OPEN.time(), IST) + STEP
            picks = [dict(session=start.isoformat(), scan_as_of=(cutoff + chart_trial.LAG).isoformat(),
                          bar_end=cutoff.isoformat(), period="opening", method="levels", direction="long",
                          symbol=replay.archive.NOVEMBER_STOCKS[0])]
            return dict(period=period, sessions=1, symbols=replay.archive.NOVEMBER_STOCKS,
                        evaluation_start=start.isoformat(), evaluation_end=end.isoformat(),
                        scan_count=len(replay.STOPS), signals=picks, signals_sha256=replay.blind_digest(picks)), {}

        with patch.object(replay, "prepare", side_effect=fake_archive), redirect_stdout(io.StringIO()):
            replay.main()
        self.assertEqual(replay.summary_for_desk()["sessions"], 4)
        target = root / "artifacts" / "desk" / replay.VERSION
        report = target / "report.json"
        original = report.read_bytes()
        summary = json.loads(original)
        summary["combined"][0]["methods"][0]["mean_gross_pct"] = 999
        report.write_text(json.dumps(summary))
        with self.assertRaisesRegex(ValueError, "combined"):
            replay.summary_for_desk()
        report.write_bytes(original)
        with patch.object(replay.strategy_tests, "PROTOCOL", {}), self.assertRaisesRegex(ValueError, "protocol"):
            replay.summary_for_desk()
        (target / "signals.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "ledger"):
            replay.summary_for_desk()
