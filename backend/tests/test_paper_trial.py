"""Synthetic registrations with two clocks verify independent research cohorts and costs."""

import json
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from backend.app import paper_trial as trial
from backend.app.loader import IST


START = datetime(2026, 11, 30, 11, tzinfo=IST)


def signal(name, minute, kind="no_match"):
    return dict(symbol=name, family="outlier", instrument_token=123, signal_direction="short",
                session=START.date().isoformat(), scan_as_of=trial.stamp(START + timedelta(minutes=minute)),
                news_kind=kind, news_coverage="partial")


class PaperLedgerTests(unittest.TestCase):
    def test_durable_registration_boundary_and_immutable_signals(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.sqlite3"
            values = [signal("PRE", -2), signal("FORWARD", 1), signal("LATE", 6)]
            with closing(trial.open_ledger(path)) as db:
                trial.register(db, START)
                trial.save_signals(db, values[:2], lambda: START + timedelta(minutes=2))
                trial.save_signals(db, values[2:], lambda: START + timedelta(minutes=10))
                trial.save_signals(db, [{**values[1], "news_kind": "specific"}], lambda: START + timedelta(minutes=35))
                upper = trial.stamp(START + timedelta(minutes=45))
                db.execute("UPDATE protocols SET as_of=?", (upper,))
                db.commit()
                self.assertEqual(db.execute("SELECT count(*) FROM paper_signals").fetchone()[0], 3)
                stored = db.execute("SELECT signal FROM paper_signals WHERE symbol='FORWARD'").fetchone()
                self.assertEqual(json.loads(stored[0])["news_kind"], "no_match")
            cohorts = trial.report(path)["cohorts"]
            self.assertEqual(cohorts["prospective"]["pending"], 1)
            self.assertEqual(cohorts["retrospective"]["pending"], 2)

    def test_paired_news_abstentions_are_flat_and_free(self):
        rows = [dict(session="2026-11-30", family="outlier", status="scored", news_coverage="partial",
                     news_kind=kind, gross_pct=move) for kind, move in [("no_match", -1), ("specific", 4)]]
        summary = trial.summarize(rows)
        self.assertEqual(summary["signals"], 2)
        metrics = {x["method"]: x for x in summary["methods"]}
        news = metrics["news_fade"]
        self.assertEqual((news["scored"], news["active"], news["net_positive"]), (2, 1, 1))
        self.assertAlmostEqual(news["mean_net_5bp_pct"], 0.475)
        self.assertAlmostEqual(news["mean_net_10bp_pct"], 0.45)
        self.assertAlmostEqual(metrics["momentum"]["mean_gross_pct"], 1.5)
        self.assertAlmostEqual(metrics["fade"]["mean_gross_pct"], -1.5)
        group = next(x for x in summary["by_news"] if x["method"] == "news_fade" and x["news_kind"] == "specific")
        self.assertEqual(group["mean_net_5bp_pct"], 0)
        self.assertIsNone(metrics["level"]["mean_net_5bp_pct"])

    def test_protocol_definition_cannot_be_replaced_under_same_version(self):
        with tempfile.TemporaryDirectory() as tmp, closing(trial.open_ledger(Path(tmp) / "ledger")) as db:
            trial.register(db, START)
            with patch.dict(trial.PROTOCOL, {"exit": "changed"}):
                with self.assertRaisesRegex(ValueError, "differs"):
                    trial.register(db, START)

    def test_scoring_never_replaces_final_outcome_or_uses_newer_signal(self):
        with tempfile.TemporaryDirectory() as tmp, closing(trial.open_ledger(Path(tmp) / "ledger")) as db:
            trial.register(db, START)
            trial.save_signals(db, [signal("NOW", 0), signal("FUTURE", 60)], lambda: START)
            outcome = {"status": "scored", "gross_pct": 1.5}
            with patch.object(trial, "score_signal", return_value=outcome) as score:
                for m in (35, 45, 40):
                    trial.score_saved(db, None, START + timedelta(minutes=m))
                self.assertEqual(score.call_count, 1)
                self.assertEqual(score.call_args.args[1]["symbol"], "NOW")
            self.assertEqual(db.execute("SELECT as_of FROM protocols").fetchone()[0], trial.stamp(START + timedelta(minutes=45)))
