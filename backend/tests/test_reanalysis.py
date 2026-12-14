"""Fictional candles and classifications. No broker, model or public data calls."""

from contextlib import closing
from datetime import datetime, timedelta
import fcntl
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from backend.app import exchange_brief, freshness, kite_capture_data, live_scanner as live, paper_trial, reanalysis
from backend.app import sector_data, sector_moves, universe_capture, workspace_activity as activity, workspace_alerts, workspace_catalysts
from backend.app.ideas import agent, ledger, on_demand, routes, worker
from backend.app.loader import IST, parse_timestamp
from backend.app.main import app
from backend.app.session_cutoff import CollectionEnded

OPEN = datetime(2026, 12, 14, 9, 15, tzinfo=IST)
PRIOR = OPEN - timedelta(days=3)
END = OPEN + 21 * live.INTERVAL
SEEN = END + timedelta(seconds=10)
URL = "/api/workspace/reanalyze/"


class ReanalysisTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.path, self.ledger = root / "cash.sqlite", root / "paper.sqlite"
        self.now = SEEN + timedelta(seconds=20)
        for mod in (live, kite_capture_data, workspace_alerts, activity):
            self.enterContext(patch.object(mod, "DATABASE", self.path))
        for mod in (workspace_catalysts, exchange_brief):
            self.enterContext(patch.object(mod, "database", return_value=root / "brief.sqlite"))
        self.enterContext(patch.object(paper_trial, "LEDGER", self.ledger))
        self.enterContext(patch.object(ledger, "STORE", root / "ideas.sqlite"))
        self.enterContext(patch.object(worker, "CANDLES", self.path))
        self.enterContext(patch.object(reanalysis, "clock", side_effect=lambda: self.now))
        self.roster = self.enterContext(patch.object(sector_data, "ensure_sector_roster", return_value=False))
        self.client = TestClient(app, base_url="http://127.0.0.1")
        self.capture()

    def capture(self, seen=SEEN):
        tokens = {f"TEST{i}": i for i in range(1, 7)}
        live.save_membership(self.path, OPEN.date(), OPEN, tokens)
        actions = dict(status="checked", symbols=[], source="synthetic", observed_at=OPEN.isoformat())
        reference = dict(session_date=PRIOR.date().isoformat(), completed_bars=75, available_at=live.timestamp(OPEN),
                         first_start=PRIOR.isoformat(), last_end=PRIOR.replace(hour=15, minute=30).isoformat())

        def fetch(token, start, end):
            if start == PRIOR:
                return [[(start + i * live.INTERVAL).isoformat(), 100, 110, 90, 100, 300] for i in range(75)], seen - timedelta(seconds=5)
            last = (91 if token < 6 else 108) + token / 100
            closes = [100] * ((end - OPEN) // live.INTERVAL) + [last]
            return [[(start + i * live.INTERVAL).isoformat(), p, p, p, p, 300] for i, p in enumerate(closes)], seen

        feed = Mock(denied=False)
        feed.candles.side_effect = fetch
        with patch.object(universe_capture, "now", return_value=seen):
            universe_capture.run_round(feed, tokens, PRIOR.date(), {}, OPEN, actions, self.path, reference)

    def watch(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            for symbol, created in (("TEST1", OPEN), ("TEST2", SEEN)):
                db.execute("INSERT INTO watch_levels(symbol,price,direction,created_at) VALUES (?,91,'support',?)",
                           (symbol, created.isoformat()))

    def test_rebuild_ranks_prices_and_shared_alerts_without_rewriting_the_capture(self):
        self.watch()
        with closing(sqlite3.connect(self.path)) as db, db:
            # A changed rank in the display cache and a later correction must both be ignored.
            db.execute("UPDATE workspace_scans SET payload=json_set(payload,'$.ranked',json('[]'))")
            live.save_inputs(db, "TEST1", 1, live.timestamp(self.now),
                             [((END - live.INTERVAL).isoformat(), END.isoformat(), 800, 800, 800, 800, 1)])
        original = live.latest_scan(self.path, self.now)
        self.assertEqual(original["ranked"], [])
        roster = "Symbol,Series,Industry,ISIN Code\n" + "".join(f"TEST{i},EQ,Demo,IN00{i}\n" for i in range(1, 7))
        with patch.object(sector_moves, "roster_at", return_value=dict(
                as_of=self.now.isoformat(), source_sha256="fixture", sectors=sector_data.parse_sectors(roster.encode()))):
            for _ in range(2):
                resp = self.client.post(URL + "charts")
                self.assertEqual(resp.status_code, 200, resp.text)
                self.assertEqual(resp.json()["data_cutoff"], original["bar_end"])
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM workspace_scans").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT symbol FROM watch_events WHERE origin='manual'").fetchall(), [("TEST1",)])
            self.assertEqual(db.execute("SELECT count(*) FROM watch_events").fetchone()[0], 7)
        self.assertEqual(live.latest_scan(self.path, self.now), original)
        with patch.object(live, "datetime", wraps=datetime) as dt, patch.object(workspace_alerts, "datetime") as adt:
            dt.now.return_value = adt.now.return_value = self.now
            chart = self.client.get("/api/workspace/charts").json()
            moves = self.client.get("/api/workspace/relative-moves").json()
            alerts = self.client.get("/api/workspace/alerts").json()
            pinned = self.client.get("/api/workspace/charts", params={"as_of": self.now.isoformat()}).json()
        self.assertEqual(pinned["ranked"], [])
        self.assertEqual(chart["ranked"][0]["close"], 91.01)
        self.assertEqual(moves["sector_outliers"][0]["symbol"], "TEST6")
        for result in (chart, moves, alerts):
            self.assertEqual(parse_timestamp(result["freshness"]["analysis_finished"]), self.now)
            self.assertEqual(parse_timestamp(result["freshness"]["data_cutoff"]), END)
        self.assertEqual(chart["as_of"], original["as_of"])
        self.assertIs(reanalysis.load_reanalysis(self.path, original, SEEN), original)
        self.assertFalse(self.ledger.exists())

    def test_older_prices_do_not_emit_new_alerts_or_become_fresh(self):
        self.watch()
        self.now += 3 * live.INTERVAL
        self.assertEqual(self.client.post(URL + "charts").json()["state"], "partial")
        source = live.latest_scan(self.path, self.now)
        self.assertEqual(freshness.chart_freshness(source, self.now)["state"], "stale")
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM watch_events WHERE origin='manual'").fetchone()[0], 0)

    def test_newer_capture_wins_and_stops_the_manual_publication(self):
        self.now += live.INTERVAL
        self.roster.side_effect = lambda *args, **kwargs: self.capture(SEEN + live.INTERVAL)
        result = self.client.post(URL + "charts")
        self.assertEqual(result.status_code, 409, result.text)
        job = activity.job_status(self.path, "charts", self.now)
        self.assertEqual(job["state"], "complete")
        self.assertNotIn("review_of", job)

    def test_duplicate_requests_busy_guard_and_active_schedule(self):
        next_run = END + live.INTERVAL
        with activity.worker_activity(self.path, "charts", lambda: SEEN) as phase:
            phase("running", "Fixture run")
            self.assertEqual(self.client.post(URL + "charts").status_code, 409)
            phase("between", "Waiting", next_run)
            with reanalysis.manual_run(self.path, "charts", "Local review"):
                self.assertEqual(self.client.post(URL + "charts").status_code, 409)
            self.assertEqual(self.client.post(URL + "charts").status_code, 200)
            self.assertEqual(activity.job_status(self.path, "charts", self.now)["next_at"], next_run.isoformat())
        with self.ledger.with_suffix(".evaluation.lock").open("a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            self.assertEqual(self.client.post(URL + "paper").status_code, 409)

    def test_paper_rechecks_do_not_duplicate_or_backdate_frozen_observations(self):
        self.assertEqual(self.client.post(URL + "charts").status_code, 200)
        first = self.now
        for _ in range(2):
            resp = self.client.post(URL + "paper")
            self.assertEqual(resp.status_code, 200, resp.text)
            self.assertEqual(parse_timestamp(resp.json()["finished_at"]), self.now)
            self.now += timedelta(seconds=5)
        with closing(sqlite3.connect(self.ledger)) as db:
            rows = db.execute("SELECT scan_as_of, frozen_at FROM paper_signals").fetchall()
            self.assertEqual(len(rows), 5)
            self.assertEqual(set(rows), {(live.timestamp(SEEN), live.timestamp(first))})
        status = freshness.paper_freshness(paper_trial.report(self.ledger), self.now)
        self.assertEqual(parse_timestamp(status["data_cutoff"]), END)
        self.assertEqual(parse_timestamp(status["analysis_finished"]), first + timedelta(seconds=5))
        self.assertIsNone(status["next_expected"])

    def test_local_origin_no_capture_corrupt_versions_and_hard_stop(self):
        for action in ("charts", "paper", "ideas"):
            self.assertEqual(self.client.post(URL + action, headers={"origin": "https://remote.invalid"}).status_code, 403)
            for t in (OPEN, OPEN.replace(hour=15, minute=30), OPEN + timedelta(days=1)):
                self.now = t
                self.assertEqual(self.client.post(URL + action).status_code, 409)
        self.roster.assert_not_called()
        self.now = SEEN
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE scan_candle_versions SET source='unexpected'")
        self.assertEqual(self.client.post(URL + "charts").status_code, 503)
        self.assertFalse(self.ledger.exists())

    def test_cutoff_during_evaluation_rolls_back_scores(self):
        self.now = OPEN.replace(hour=15, minute=29, second=59)

        def crosses_close(*_args):
            self.now = OPEN.replace(hour=15, minute=30)
            return {"status": "pending"}

        with patch.object(paper_trial, "score_signal", side_effect=crosses_close):
            self.assertEqual(self.client.post(URL + "paper").status_code, 409)
        with closing(sqlite3.connect(self.ledger)) as db:
            self.assertIsNone(db.execute("SELECT as_of FROM protocols").fetchone()[0])
            self.assertEqual(db.execute("SELECT count(outcome) FROM paper_signals").fetchone()[0], 0)

    def test_ideas_use_local_filters_by_default_even_with_an_engine_selected(self):
        with ledger.connect() as db:
            ledger.set_ai_enabled(db, True, self.now)
        with patch.object(worker, "fetch_ban_list") as ban, patch.object(agent, "make_engine") as make:
            resp = self.client.post(URL + "ideas")
            self.assertEqual(resp.status_code, 200, resp.text)
            self.assertIn("No AI used", resp.json()["message"])
            ban.assert_not_called()
            make.assert_not_called()
        with patch.object(routes, "datetime") as dt:
            dt.now.return_value = self.now
            data = self.client.get("/api/ideas").json()
            self.assertEqual(data["run"]["ai_calls"], 0)
            self.assertEqual(len(data["run"]["detail"]["excluded"]), 5)
            self.assertIsNone(data["freshness"]["next_expected"])
            with ledger.connect() as db:
                ledger.start_run(db, self.now)
            current = self.client.get("/api/ideas").json()["freshness"]
            self.assertEqual(current["state"], "updating")
            self.assertEqual(parse_timestamp(current["analysis_finished"]), self.now)
            self.assertEqual(parse_timestamp(current["data_cutoff"]), END)

    def test_ideas_explicit_opt_in_and_recent_capture_required(self):
        with patch.object(agent, "make_engine", return_value=agent.FakeEngine({})) as make:
            for invalid in ({"use_ai": 1}, {"use_ai": "true"}, {"use_ai": True, "engine": "other"}):
                self.assertEqual(self.client.post(URL + "ideas", json=invalid).status_code, 422)
            self.assertEqual(self.client.post(URL + "ideas", json={"use_ai": True}).status_code, 409)
            with ledger.connect() as db:
                ledger.set_ai_enabled(db, True, self.now)
                ledger.set_setting(db, "engine", "codex", self.now)
                ledger.set_setting(db, "model", "fake", self.now)
            make.assert_not_called()
            with patch.object(worker, "fetch_ban_list", return_value=None):
                resp = self.client.post(URL + "ideas", json={"use_ai": True})
                self.assertEqual(resp.status_code, 200, resp.text)
            self.assertEqual(make.call_args.args[0], "codex")
            self.assertEqual(make.call_args.kwargs["model"], "fake")
            self.now += live.INTERVAL
            for opt_in in (False, True):
                self.assertEqual(self.client.post(URL + "ideas", json={"use_ai": opt_in}).status_code, 409)
            make.assert_called_once()

    def test_ai_login_is_checked_before_any_input_and_command_time_is_bounded(self):
        with ledger.connect() as db:
            ledger.set_ai_enabled(db, True, self.now)
        deadline = self.now + timedelta(seconds=4)
        engine = on_demand.subscription_engine(lambda: self.now, deadline)
        engine.binary = "fictional-test-cli"
        with patch.object(on_demand.subprocess, "run") as run:
            run.return_value = Mock(returncode=0, stdout='{"authMethod":"api_key"}')
            with self.assertRaises(agent.EngineError):
                engine({"evidence": "fixture"})
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][1:], ["auth", "status"])
            self.assertNotIn("input", run.call_args.kwargs)
            self.assertEqual(run.call_args.kwargs["timeout"], 4)
            self.now = deadline
            with self.assertRaises(CollectionEnded):
                engine({})
            run.assert_called_once()
