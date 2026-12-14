"""Full-universe scan tests use fictional stock masters and fictional price responses."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import date, datetime, time, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

from backend.app import kite_watchlist, live_scanner as live, universe_capture as job
from backend.app.kite_check import CheckError, KiteHTTPError
from backend.app.kite_capture_data import collector_lock
from backend.app.loader import IST
from backend.app.session_cutoff import CollectionEnded
from backend.tests.test_kite_watchlist import cash, master, option

OPEN = datetime(2026, 11, 30, 9, 15, tzinfo=IST)
PRIOR = OPEN - timedelta(days=3)
END = OPEN + 21 * job.INTERVAL
OBSERVED = END + timedelta(seconds=17)
TOKEN = "token invented:fixture"


def synthetic_bars(start, closes):
    result = []
    for i, price in enumerate(closes):
        dt = start + i * job.INTERVAL
        result.append([dt.isoformat(), price, max(price, 110) if start == PRIOR else price,
                       min(price, 90) if start == PRIOR else price, price, 300])
    return result


def dated_cash_master(symbols):
    return {"available_at": live.timestamp(OPEN), "stock_cas": {
        "trade_date": PRIOR.date().isoformat(), "observed_at": live.timestamp(OPEN),
        "members": list(symbols), "ineligible_members": [], "source_url": "https://example.invalid/cash-master"}}


class ScannerTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(job, "ensure_sector_roster", return_value=True))
        self.temp = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(self.temp) / "capture.sqlite"
        self.actions = {"status": "checked", "source": "synthetic", "observed_at": OPEN.isoformat(), "symbols": []}

    def test_concurrent_launch_rejected_before_login_and_lock_released(self):
        with patch.object(job, "now", return_value=OBSERVED), patch.object(job, "DATABASE", self.path), \
                patch.object(job, "interactive_authorization") as login:
            with collector_lock(self.path), self.assertRaisesRegex(CheckError, "already running"):
                job.run_universe(watch=True)
            login.assert_not_called()
        with collector_lock(self.path):
            pass

    def test_watch_can_sign_in_premarket_and_waits_until_the_first_completed_candle(self):
        early = OPEN.replace(hour=9, minute=19, second=42)
        first_bar = OPEN + job.INTERVAL
        clock = [early]
        def wake(seconds):
            clock[0] += timedelta(seconds=seconds)
        def sync(*_args, **_kwargs):
            self.assertEqual(clock[0], first_bar)
            return {"EXAMPLE": 1}
        with patch.object(job, "DATABASE", self.path), patch.object(job, "now", side_effect=lambda: clock[0]), \
                patch.object(job.time, "sleep", side_effect=wake) as sleep, \
                patch.object(job, "interactive_authorization", return_value=TOKEN) as login, \
                patch.object(job, "load_watchlist", side_effect=sync), \
                patch.object(job, "action_symbols", return_value=self.actions), \
                patch.object(job, "dated_cas_reference", return_value=None), \
                patch.object(job, "previous_session", return_value=(PRIOR.date(), {})), \
                patch.object(job, "run_round", side_effect=KeyboardInterrupt):
            job.run_universe(watch=False)
            login.assert_not_called()
            with self.assertRaises(KeyboardInterrupt):
                job.run_universe(watch=True)
            login.assert_called_once()
            sleep.assert_called_once_with(18)
            clock[0] = early.replace(hour=5)
            job.run_universe(watch=True)
            login.assert_called_once()

    def test_dynamic_membership_and_observation_time(self):
        nse = master(cash("INFY", 7), cash("EXAMPLE", 12), cash("NIFTY", 5),
                     cash("BANKNIFTY", 13, segment="INDICES"), cash("NOOPTION", 6))
        nfo = master(option("EXAMPLE", 100), option("NIFTY", 101), option("BANKNIFTY", 102),
                     option("INFY", 103, expiry="2026-11-29"))
        with patch.object(kite_watchlist, "_download", side_effect=[nse, nfo]), patch.object(kite_watchlist, "datetime") as clock:
            clock.now.return_value = OPEN
            admitted = kite_watchlist.load_watchlist(OPEN.date(), TOKEN, all_stocks=True)
        self.assertEqual(admitted, {"EXAMPLE": 12})
        self.assertEqual(live.latest_scan(self.path, OBSERVED)["state"], "waiting")
        self.assertFalse(self.path.exists())
        live.save_membership(self.path, OPEN.date(), OPEN, admitted)
        self.assertIsNone(live.membership_at(self.path, OPEN - timedelta(seconds=1)))
        self.assertEqual(live.membership_at(self.path, OPEN)["symbols"], ["EXAMPLE"])
        with self.assertRaises(ValueError):
            live.save_membership(self.path, OPEN.date(), OPEN, {"CONFLICT": 99})

    def test_market_reference_handles_weekends_and_rejects_shortened_session(self):
        self.enterContext(patch.object(job, "now", return_value=OBSERVED))
        feed = Mock(auth=TOKEN)
        rows = synthetic_bars(PRIOR, [100] * 75)
        feed.candles.return_value = (rows, OPEN)
        with patch.object(job, "request_data", return_value={job.INDEX: {"instrument_token": 111}}):
            date, evidence = job.previous_session(feed, OPEN)
            self.assertEqual(date, PRIOR.date())
            self.assertEqual(evidence["completed_bars"], 75)
            self.assertEqual(evidence["first_start"], PRIOR.isoformat())
            self.assertEqual(evidence["available_at"], live.timestamp(OPEN))
            feed.candles.return_value = (rows[:-1], OPEN)
            with self.assertRaisesRegex(CheckError, "incomplete"):
                job.previous_session(feed, OPEN)

    def test_cash_close_regime_boundaries_and_special_sessions(self):
        for day in (date(2026, 7, 31), date(2026, 12, 7)):
            for cas in (True, False, None):
                self.assertEqual(job.continuous_close(day, cas_eligible=cas), time(15, 30))
        for day in (date(2026, 8, 3), date(2026, 12, 4)):
            self.assertEqual(job.continuous_close(day, cas_eligible=True), time(15, 15))
            self.assertEqual(job.continuous_close(day, cas_eligible=False), time(15, 30))
            self.assertIsNone(job.continuous_close(day, cas_eligible=None))
            self.assertIsNone(job.continuous_close(day, cas_eligible=True, regular=False))
        self.assertIsNone(job.continuous_close(date(2026, 11, 8), cas_eligible=True))

    def test_prior_cash_eligibility_requires_exact_date_and_asof_and_excludes_auction(self):
        prior = synthetic_bars(PRIOR, [100] * 72 + [999, 999, 999])
        current = synthetic_bars(OPEN, [100] * 20 + [91])
        for case in ("eligible", "ineligible", "unknown", "wrong_day", "future"):
            with self.subTest(case=case):
                feed = Mock(denied=False)
                feed.candles.side_effect = lambda _, start, end: (prior if start == PRIOR else current, OBSERVED)
                evidence = dated_cash_master(["TEST"] if case != "unknown" else [])
                master = evidence["stock_cas"]
                if case == "ineligible":
                    master.update(members=[], ineligible_members=["TEST"])
                if case == "wrong_day":
                    master["trade_date"] = OPEN.date().isoformat()
                if case == "future":
                    master["observed_at"] = live.timestamp(OBSERVED + job.INTERVAL)
                bases = {}
                with patch.object(job, "now", return_value=OBSERVED):
                    result, _ = job.run_round(feed, {"TEST": 1}, PRIOR.date(), bases, OPEN,
                                              self.actions, self.path.with_name(case+".sqlite"), evidence)
                if case in ("eligible", "ineligible"):
                    self.assertEqual(bases["TEST"][1], 110 if case == "eligible" else 999)
                else:
                    self.assertEqual(result["coverage"]["TEST"], "missing_previous_session")
                    self.assertNotIn("TEST", bases)

    def test_end_to_end_rank_and_alerts_only_for_real_time_cycle(self):
        tokens = {f"EXAMPLE{i}": i + 1 for i in range(8)}
        tokens.update({"EXDATE": 77, "GAP": 99})
        self.actions["symbols"] = ["EXDATE"]
        previous = synthetic_bars(PRIOR, [100] * 72)
        # Each row is still offered a forming candle; the common cutoff must reject it.
        feed = Mock(denied=False)
        def fetch(token, start, end):
            self.assertLess(end, END)
            if start == PRIOR:
                self.assertEqual(end, PRIOR.replace(hour=15, minute=14, second=59))
                return previous, OBSERVED - timedelta(seconds=3)
            self.assertEqual((start, end), (OPEN, END - timedelta(seconds=1)))
            current = synthetic_bars(OPEN, [100.0] * 20 + [91 + token / 100, 4000])
            if token == 99:
                del current[6]
            return current, OBSERVED
        feed.candles.side_effect = fetch
        bases = {}
        with patch.object(job, "now", return_value=OBSERVED):
            first, cutoff = job.run_round(feed, tokens, PRIOR.date(), bases, OPEN, self.actions, self.path, dated_cash_master(tokens))
        self.assertEqual(cutoff, END)
        self.assertEqual((first["screened"], first["qualified"], first["universe_size"]), (8, 8, 10))
        self.assertEqual(first["coverage"]["GAP"], "missing_current_bars")
        self.assertEqual(first["coverage"]["EXDATE"], "known_ex_date")
        self.assertEqual(first["state"], "partial")
        ranked = first["ranked"]
        self.assertEqual(len(ranked), 5)
        self.assertEqual(ranked[0]["symbol"], "EXAMPLE0")
        self.assertEqual(ranked[0]["direction"], "support")
        self.assertEqual(ranked[0]["level"], 90)
        self.assertEqual(len(ranked[0]["bars"]), 21)
        self.assertEqual(max(r["high"] for r in ranked[0]["bars"]), 100)
        self.assertTrue(all(datetime.fromisoformat(b["available_at"]) <= OBSERVED for b in ranked[0]["bars"]))
        with closing(sqlite3.connect(self.path)) as db:
            ledger = db.execute("SELECT ranked_all,prices,receipts FROM workspace_scans").fetchone()
            self.assertEqual(len(json.loads(ledger[0])), 8)
            self.assertNotIn("GAP", json.loads(ledger[1]))
            self.assertIn("EXDATE", json.loads(ledger[1]))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM watch_events").fetchone()[0], 8)
        self.assertEqual(live.latest_scan(self.path, OBSERVED - timedelta(seconds=1))["state"], "waiting")
        self.assertEqual(live.latest_scan(self.path, OBSERVED + 2 * job.INTERVAL)["state"], "stale")

    def test_unavailable_actions_suppress_auto_events_and_prior_gaps_stay_unknown(self):
        feed = Mock(denied=False)
        previous = synthetic_bars(PRIOR, [100] * 72)
        current = synthetic_bars(OPEN, [100] * 20 + [91])
        def fetch(token, start, end):
            if start.date() == PRIOR.date():
                return previous if token == 1 else previous[:-1], OBSERVED
            return current, OBSERVED
        feed.candles.side_effect = fetch
        self.actions["status"] = "unavailable"
        with patch.object(job, "now", return_value=OBSERVED):
            result, _ = job.run_round(feed, {"EXAMPLE": 1, "MISSING": 2}, PRIOR.date(), {}, OPEN, self.actions, self.path, dated_cash_master(["EXAMPLE", "MISSING"]))
        self.assertEqual(result["state"], "partial")
        self.assertEqual(result["coverage"], {"EXAMPLE": "qualified", "MISSING": "missing_previous_session"})
        self.assertIn("provisional", result["message"])
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM watch_events").fetchone()[0], 0)

    def test_candle_ledger_retains_only_changes_with_their_actual_receipt_times(self):
        feed = Mock(denied=False)
        bases = {}
        for offset, final in [(0, 91), (12, 91), (14, 92), (16, 91)]:
            seen = OBSERVED + timedelta(seconds=offset)
            def fetch(token, start, end):
                # A cross-session request on this feed would truncate the previous date.
                if start.date() != end.date():
                    return synthetic_bars(PRIOR, [100] * 54) + synthetic_bars(OPEN, [100] * 20 + [final]), seen
                if start == PRIOR:
                    return synthetic_bars(PRIOR, [100] * 72), seen - timedelta(seconds=2)
                return synthetic_bars(OPEN, [100] * 20 + [final]), seen
            feed.candles.side_effect = fetch
            with patch.object(job, "now", return_value=seen):
                job.run_round(feed, {"EXAMPLE": 7}, PRIOR.date(), bases, OPEN, self.actions, self.path, dated_cash_master(["EXAMPLE"]))
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM scan_candle_versions").fetchone()[0], 95)
            prior_seen = db.execute("SELECT DISTINCT available_at FROM scan_candle_versions WHERE bar_start < ?",
                                    (OPEN.isoformat(),)).fetchall()
            self.assertEqual(prior_seen, [(live.timestamp(OBSERVED - timedelta(seconds=2)),)])
            versions = db.execute("SELECT close,available_at FROM scan_candle_versions WHERE bar_end=? ORDER BY available_at",
                                  (END.isoformat(),)).fetchall()
            self.assertEqual(versions, [(value, live.timestamp(OBSERVED + timedelta(seconds=offset)))
                                        for value, offset in [(91, 0), (92, 14), (91, 16)]])
        requested = [(start, end) for (_token, start, end), _kwargs in feed.candles.call_args_list]
        self.assertEqual(requested, [(PRIOR, PRIOR.replace(hour=15, minute=14, second=59))]
                         + [(OPEN, END - timedelta(seconds=1))] * 4)

    def test_deadline_between_requests_preserves_prior_without_publishing_a_current_price(self):
        feed = Mock(denied=False)
        deadline = END + job.INTERVAL
        bases = {}
        clock = [OBSERVED]
        def fetch(token, start, end):
            self.assertEqual(start, PRIOR)
            clock[0] = deadline
            return synthetic_bars(PRIOR, [100] * 72), deadline
        feed.candles.side_effect = fetch
        with patch.object(job, "now", side_effect=lambda: clock[0]):
            scan, _ = job.run_round(feed, {"EXAMPLE": 7}, PRIOR.date(), bases, OPEN, self.actions, self.path, dated_cash_master(["EXAMPLE"]))
        self.assertEqual(scan["coverage"]["EXAMPLE"], "cycle_deadline")
        self.assertEqual(bases["EXAMPLE"][3], deadline)
        feed.candles.assert_called_once()
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM scan_candle_versions").fetchone()[0], 72)
            self.assertEqual(json.loads(db.execute("SELECT prices FROM workspace_scans").fetchone()[0]), {})

    def test_authenticated_collector_handoff_uses_existing_in_memory_authorization(self):
        with patch.object(job, "DATABASE", self.path), patch.object(job, "now", return_value=OBSERVED), \
                patch.object(job, "interactive_authorization") as login, \
                patch.object(job, "load_watchlist", return_value={"EXAMPLE": 7}) as load:
            self.assertEqual(job.collect_session(True, True, OPEN, OPEN + job.INTERVAL, auth=TOKEN), 0)
            login.assert_not_called()
            load.assert_called_once_with(OPEN.date(), TOKEN, all_stocks=True)

    def test_throttled_requests_retry_once_and_denied_session_stops_other_reads(self):
        self.enterContext(patch.object(job, "now", return_value=OBSERVED))
        feed = job.HistoryFeed(TOKEN)
        with patch.object(job.time, "sleep"), patch.object(job, "request_data",
                side_effect=[KiteHTTPError(429), {"candles": []}, KiteHTTPError(403)]) as request:
            self.assertEqual(feed.candles(1, OPEN, END)[0], [])
            with self.assertRaises(KiteHTTPError):
                feed.candles(1, OPEN, END)
            with self.assertRaisesRegex(CheckError, "authorization expired"):
                feed.candles(2, OPEN, END)
        self.assertEqual(request.call_count, 3)

    def test_no_scan_or_instrument_sync_starts_at_hard_stop(self):
        for watch, sync_only in ((True, False), (False, False), (False, True)):
            with patch.object(job, "now", return_value=OPEN.replace(hour=15, minute=30)), \
                    patch.object(job, "interactive_authorization") as login:
                self.assertEqual(job.run_universe(watch, sync_only), 0)
                login.assert_not_called()

    def test_watch_exits_at_deadline_without_requesting_the_closing_bar(self):
        opening = OPEN.replace(month=12, day=7)
        clock = [opening.replace(hour=15, minute=29, second=58)]
        cutoff = opening.replace(hour=15, minute=25)
        snapshot = dict(screened=1, qualified=0, message="Synthetic observation")
        def wake(seconds):
            clock[0] += timedelta(seconds=seconds)
        with patch.object(job, "now", side_effect=lambda: clock[0]), \
                patch.object(job.time, "sleep", side_effect=wake) as sleep, \
                patch.object(job, "load_watchlist", return_value={"TEST": 7}), \
                patch.object(job, "save_membership"), patch.object(job, "action_symbols", return_value=self.actions), \
                patch.object(job, "previous_session", return_value=(None, None)), \
                patch.object(job, "run_round", return_value=(snapshot, cutoff)) as scan:
            self.assertEqual(job.collect_session(True, False, opening, opening + job.INTERVAL, auth=TOKEN), 0)
            scan.assert_called_once()
            sleep.assert_called_once_with(2)

    def test_queued_history_request_rechecks_clock_after_rate_limit_wait(self):
        deadline = OPEN.replace(hour=15, minute=30)
        clock = [deadline - timedelta(milliseconds=100)]
        def cross_deadline(_seconds):
            clock[0] = deadline
        with patch.object(job, "now", side_effect=lambda: clock[0]), \
                patch.object(job.time, "sleep", side_effect=cross_deadline), \
                patch.object(job, "request_data") as request:
            feed = job.HistoryFeed(TOKEN)
            with self.assertRaises(CollectionEnded):
                feed.candles(1, OPEN, END)
            request.assert_not_called()

    def test_closed_last_session_is_not_presented_as_current(self):
        end = OPEN.replace(hour=15, minute=15)
        live.save_scan(self.path, end, end + timedelta(minutes=1), PRIOR.date(), OPEN, {"EX": "outside_rule"},
                       [], {"EX": 91}, {"EX": live.timestamp(end)}, self.actions)
        self.assertEqual(live.latest_scan(self.path, end + timedelta(hours=1))["state"], "closed")
        self.assertEqual(live.latest_scan(self.path, end + timedelta(days=1))["state"], "stale")

    def test_later_legacy_auction_rows_do_not_hide_the_repaired_closing_scan(self):
        end = OPEN.replace(hour=15, minute=15)
        def save(stop, available):
            live.save_scan(self.path, stop, available, PRIOR.date(), OPEN, {"EX": "qualified"},
                           [], {"EX": 91}, {"EX": live.timestamp(available)}, self.actions)
        save(end, end + timedelta(seconds=45))
        with patch.object(live, "RULE", "cash-level-review-live-v1"):
            save(end, end + timedelta(seconds=50))
            save(end + 3 * job.INTERVAL, end + 3 * job.INTERVAL + timedelta(seconds=45))
        for delta, state in ((timedelta(hours=1), "closed"), (timedelta(days=1), "stale")):
            found = live.latest_scan(self.path, end + delta)
            self.assertEqual((found["state"], found["rule_version"], found["bar_end"]),
                             (state, live.RULE, live.timestamp(end)))

    def test_only_fresh_final_bar_is_dispatched_to_alerts(self):
        end = OPEN.replace(hour=15, minute=15)
        with patch("backend.app.workspace_alerts.process_scan") as process:
            for lag in [295, 301]:
                seen = end + timedelta(seconds=lag)
                live.save_scan(self.path, end, seen, PRIOR.date(), OPEN, {"EX": "known_ex_date"}, [],
                               {"EX": 91}, {"EX": live.timestamp(seen)}, self.actions)
            process.assert_called_once()
            self.assertEqual(process.call_args.args[-1], {"EX": 91})
