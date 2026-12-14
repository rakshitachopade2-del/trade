"""One-shot schedule and source checks with isolated data and a fake launchd."""

import json
import plistlib
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import call, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app import brief_controls as controls, brief_jobs, brief_schedule as schedule, exchange_brief
from backend.app.earnings_release_sources import locked
from backend.app.loader import IST
from backend.app.workspace_activity import job_status, research_status, workspace_activity

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=IST)
ALARM = datetime(2026, 12, 15, 6, 45, tzinfo=IST)
URL = "/api/workspace/brief-schedule"
MANUAL = "/api/workspace/reanalyze/"


class BriefControlsTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.file = self.temp / "agents" / "schedule.plist"
        self.db = self.temp / "data" / "test.sqlite"
        self.enterContext(patch.object(exchange_brief, "database", return_value=self.db))
        self.clock = self.enterContext(patch.object(exchange_brief, "now_ist", return_value=NOW))
        self.enterContext(patch.object(schedule, "PLIST", self.file))
        self.enterContext(patch.object(schedule.sys, "platform", "darwin"))
        self.enterContext(patch.object(Path, "home", return_value=self.temp))
        self.enterContext(patch.object(schedule, "mac_uses_ist", return_value=True))
        self.loaded = False
        self.launchctl = self.enterContext(patch.object(schedule, "launchctl", side_effect=self.launch))
        self.run_job = self.enterContext(patch.object(brief_jobs, "run_job", wraps=brief_jobs.run_job))
        app = FastAPI()
        app.include_router(controls.router)
        self.client = TestClient(app, base_url="http://127.0.0.1:8000")

    def launch(self, operation, *args, **kwargs):
        if operation == "print":
            return subprocess.CompletedProcess([], 0 if self.loaded else 1,
                                               f"{self.file} {schedule.ROOT} {schedule.MODULE}")
        self.assertIn(operation, {"bootstrap", "bootout"})
        self.loaded = operation == "bootstrap"

    def put(self, at=ALARM, **kwargs):
        return self.client.put(URL, json={"scheduled_at": at.isoformat(), **kwargs})

    def test_off_by_default_replace_cancel_and_reject_late_wake(self):
        self.assertEqual(self.client.get(URL).json()["state"], "off")
        self.assertFalse(self.file.exists())
        self.launchctl.assert_not_called()
        result = self.put(include_news=True)
        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.json()["include_news"])
        agent = plistlib.loads(self.file.read_bytes())
        self.assertEqual(agent["StartCalendarInterval"], {"Month": 12, "Day": 15, "Hour": 6, "Minute": 45})
        self.assertEqual(agent["ProgramArguments"][-2:], [ALARM.isoformat(), "--include-news"])
        self.assertTrue(agent["RunAtLoad"])
        self.assertEqual(schedule.pending_time(NOW), ALARM.isoformat())
        later = ALARM + timedelta(hours=1)
        self.assertFalse(self.put(later).json()["include_news"])
        self.clock.return_value = ALARM
        schedule.run_due(ALARM, True)
        self.assertEqual(schedule.pending_time(ALARM), later.isoformat())
        self.assertEqual(self.client.delete(URL).json()["state"], "off")
        self.assertFalse(self.file.exists())
        self.clock.return_value = later
        schedule.run_due(later, False)
        self.run_job.assert_not_called()

    def test_activity_only_announces_opted_in_jobs_and_preserves_earlier_scanner_wakes(self):
        self.enterContext(patch("backend.app.workspace_activity.datetime")).now.return_value = NOW
        self.enterContext(patch("backend.app.workspace_activity.job_status",
                                side_effect=lambda *args: {"next_at": None}))
        self.enterContext(patch("backend.app.ideas.routes.activity_status", return_value={}))
        wake = None
        self.enterContext(patch("backend.app.workspace_activity.research_status",
                                side_effect=lambda *args: {"next_at": wake}))
        self.assertIsNone(workspace_activity()["jobs"]["earnings"]["next_at"])
        self.put()
        jobs = workspace_activity()["jobs"]
        self.assertEqual(jobs["earnings"]["next_at"], ALARM.isoformat())
        self.assertIsNone(jobs["news"]["next_at"])
        self.put(include_news=True)
        self.assertEqual(workspace_activity()["jobs"]["news"]["next_at"], ALARM.isoformat())
        wake = (NOW + timedelta(minutes=5)).isoformat()
        self.assertEqual(workspace_activity()["jobs"]["news"]["next_at"], wake)
        self.client.delete(URL)
        self.assertIsNone(workspace_activity()["jobs"]["earnings"]["next_at"])

    def test_single_use_guard_blocks_early_and_duplicate_invocations(self):
        self.put(include_news=True)
        schedule.run_due(ALARM, True)
        self.run_job.assert_not_called()
        self.clock.return_value = ALARM + timedelta(minutes=20)
        self.run_job.side_effect = lambda job: {"job": job, "state": "complete"}
        with patch("builtins.print"):
            schedule.run_due(ALARM, True)
            schedule.run_due(ALARM, True)
        self.assertEqual(self.run_job.call_args_list, [call("earnings"), call("news")])
        self.assertEqual(self.client.get(URL).json()["state"], "off")
        self.assertFalse(self.file.exists())
        self.assertEqual(self.put(ALARM + timedelta(days=1)).status_code, 200)

    def test_missed_date_does_not_run_after_cutoff_or_next_year(self):
        self.put()
        for now in (ALARM.replace(hour=15, minute=30), ALARM.replace(year=2027)):
            self.clock.return_value = now
            schedule.run_due(ALARM, False)
            self.assertEqual(self.client.get(URL).json()["state"], "missed")
            self.assertIsNone(schedule.pending_time(now))
        self.run_job.assert_not_called()

    def test_invalid_schedule_and_nonlocal_writes_do_not_touch_launchd(self):
        for at in (NOW, ALARM.replace(hour=15, minute=30), ALARM.replace(tzinfo=None), ALARM.replace(second=1)):
            self.assertEqual(self.put(at).status_code, 422)
        self.assertEqual(self.put(include_news="false").status_code, 422)
        for method, url in [("PUT", URL), ("DELETE", URL), ("POST", MANUAL + "news"), ("POST", MANUAL + "earnings")]:
            response = self.client.request(method, url, headers={"Origin": "https://example.org"},
                                           json={"scheduled_at": ALARM.isoformat()})
            self.assertEqual(response.status_code, 403)
        self.launchctl.assert_not_called()

    def test_restore_existing_alarm_if_replacement_fails(self):
        self.put()
        original = self.file.read_bytes()
        self.launchctl.side_effect = [
            subprocess.CompletedProcess([], 0), None, subprocess.CalledProcessError(1, []), None,
        ]
        self.assertEqual(self.put(ALARM + timedelta(minutes=5)).status_code, 503)
        self.assertEqual(self.file.read_bytes(), original)
        self.assertEqual(self.launchctl.call_args.args[0], "bootstrap")

    def test_broken_or_foreign_schedule_is_not_overwritten(self):
        self.file.parent.mkdir()
        for data in (b"<?xml version='1.0'?><plist>", plistlib.dumps({"WorkingDirectory": "/other"})):
            self.file.write_bytes(data)
            self.assertEqual(self.client.get(URL).json()["state"], "unavailable")
            self.assertEqual(self.put().status_code, 409)
            self.assertEqual(self.client.delete(URL).status_code, 409)
            self.assertEqual(self.file.read_bytes(), data)
        self.launchctl.assert_not_called()

    def test_manual_reanalysis_has_its_own_cutoff_and_does_not_consume_schedule(self):
        self.put()
        for job in ("earnings", "news"):
            result = {"job": job, "state": "partial", "message": "Fixture", "finished_at": NOW.isoformat()}
            with patch.object(controls.subprocess, "run", return_value=subprocess.CompletedProcess(
                [], 0, json.dumps(result)
            )) as child:
                self.assertEqual(self.client.post(MANUAL + job).json(), result)
                self.assertEqual(child.call_args.args[0][-2:], ["backend.app.brief_jobs", job])
                child.return_value.stdout = json.dumps({"state": "busy", "message": "Running"})
                self.assertEqual(self.client.post(MANUAL + job).status_code, 409)
                self.clock.return_value = NOW.replace(hour=15, minute=30)
                self.assertEqual(self.client.post(MANUAL + job).status_code, 409)
                self.assertEqual(child.call_count, 2)
                self.clock.return_value = NOW
        self.assertEqual(self.client.get(URL).json()["scheduled_at"], ALARM.isoformat())

    def test_manual_checks_take_locks_and_publish_worker_activity(self):
        self.db.parent.mkdir()
        with locked(self.db.with_suffix(".brief.lock")):
            self.assertEqual(self.run_job("earnings")["state"], "busy")
        with locked(self.db.with_suffix(".catalyst.lock")):
            self.assertEqual(self.run_job("news")["state"], "busy")
        with locked(self.db.with_suffix(".review.lock")):
            self.assertEqual(self.run_job("news")["state"], "busy")

        def news(path, *, force, fetch, wait):
            self.assertTrue(force)
            self.assertFalse(wait)
            self.assertEqual(research_status(path, "news", NOW)["state"], "running")
            return [{"status": state, "checked_at": NOW.isoformat()} for state in ("ok", "partial")]

        def earnings(path, clock, fetch, started, deadline):
            self.assertEqual(job_status(path, "earnings", clock())["state"], "running")
            return {"status": "ready", "message": "Synthetic test"}

        with patch.object(brief_jobs.catalyst_sources, "capture", side_effect=news), \
                patch.object(brief_jobs, "save_new_reviews") as review, \
                patch.object(exchange_brief, "_collect_started", side_effect=earnings):
            self.assertEqual(self.run_job("news")["state"], "partial")
            review.assert_called_once_with(brief_jobs.DATABASE, self.db, NOW.date(), NOW, news_at=NOW)
            self.assertEqual(self.run_job("earnings")["state"], "complete")
