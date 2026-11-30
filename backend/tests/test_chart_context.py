"""Fictional OHLC inputs for closed timeframe and benchmark-boundary checks."""

from datetime import date, datetime, time, timedelta
from unittest import TestCase
from unittest.mock import Mock, patch
from tempfile import TemporaryDirectory
from pathlib import Path
from contextlib import closing
from dataclasses import replace

from backend.app.chart_context import timeframe_context, live_chart_context
from backend.app.live_scanner import open_store, save_inputs
from backend.app.live_relative import add_filing_context, observed_market, relative_snapshot, relative_view
from backend.app.universe_capture import market_context, run_round
from backend.app.models import Bar
from backend.app.loader import IST
from backend.app.kite_capture_data import INTERVAL


def bars(day):
    start = datetime.combine(day, time(9, 15), IST)
    return [Bar("EXAMPLE", start + i * INTERVAL, start + (i+1)*INTERVAL, start + (i+1)*INTERVAL,
                100+i, 102+i, 99+i, 101+i, 10, "synthetic-test") for i in range(75)]


def as_tuple(b):
    return (b.bar_start.isoformat(), b.bar_end.isoformat(), b.open, b.high, b.low, b.close, b.volume)


class ContextTests(TestCase):
    def setUp(self):
        self.end = date(2025, 12, 2)
        self.days = [self.end - timedelta(days=i) for i in reversed(range(35)) if (self.end - timedelta(days=i)).weekday() < 5]
        self.sessions = [(d, "regular") for d in self.days]
        self.index = {(b.symbol, b.bar_start): b for d in self.days for b in bars(d)}
        self.at = datetime.combine(self.end, time(10, 16), IST)

    def frames(self, **kwargs):
        return {r["label"]: r for r in timeframe_context(self.index, "EXAMPLE", self.sessions, self.at, **kwargs)}

    def test_session_alignment_and_completed_calendar_periods(self):
        f = self.frames()
        self.assertEqual(set(f), {"15m","30m","1h","4h","1w","1mo"})
        self.assertAlmostEqual(f["1h"]["return_pct"], 12.0)
        self.assertEqual(f["4h"]["bar_end"], "2025-12-01T13:15:00+05:30")
        for key in ("1mo","1w"):
            self.assertEqual(f[key]["bar_end"], "2025-11-28T15:30:00+05:30")
            self.assertEqual(f[key]["source"], ["synthetic-test"])
        self.assertEqual(f["1w"]["bar_start"][:10], "2025-11-24")
        self.assertEqual(f["1mo"]["bar_start"][:10], "2025-11-03")

    def test_missing_late_and_split_observations_stay_unknown(self):
        t = datetime.combine(self.end, time(10, 10), IST)
        b = self.index["EXAMPLE", t]
        self.index["EXAMPLE", t] = replace(b, available_at=self.at+INTERVAL, close=9999)
        f = self.frames(actions=[("EXAMPLE", date(2025,11,25), date(2025,11,20), "test")])
        self.assertEqual(f["15m"]["status"], "unknown")
        self.assertEqual(f["1w"]["status"], "unknown")
        self.assertEqual(f["1mo"]["status"], "unknown")
        self.sessions = self.sessions[-3:]
        self.assertEqual(self.frames()["1mo"]["status"], "unknown")

    def test_scan_cutoff_can_precede_receipt(self):
        f = self.frames(cutoff=self.at.replace(hour=10, minute=10))
        self.assertEqual(f["15m"]["bar_end"][11:16], "10:00")
        self.assertEqual(f["1h"]["bar_end"][:10], "2025-12-01")

    def test_continuous_session_ends_exclude_auction_bars_and_unknown_days(self):
        closes = {day: time(15, 15) for day in self.days}
        f = self.frames(session_closes=closes)
        self.assertEqual(f["1w"]["bar_end"], "2025-11-28T15:15:00+05:30")
        self.assertEqual(f["1w"]["rule_version"], "completed-continuous-cash-timeframes-v2")
        closes[date(2025, 11, 26)] = None
        self.assertEqual(self.frames(session_closes=closes)["1w"]["status"], "unknown")

    def test_live_ledger_uses_asof_versions_at_exact_cutoff(self):
        with TemporaryDirectory() as tmp, closing(open_store(Path(tmp)/"test.db")) as db:
            b = bars(self.end)
            seen = self.at.isoformat(timespec="microseconds")
            save_inputs(db, "EXAMPLE", 9, seen, list(map(as_tuple, b[:12])))
            changed = replace(b[11], close=10000, high=10001)
            save_inputs(db, "EXAMPLE", 9, (self.at+INTERVAL).isoformat(timespec="microseconds"), [as_tuple(changed)])
            out = live_chart_context(db, {"EXAMPLE"}, {"EXAMPLE": (9, [])}, None, self.at-timedelta(minutes=1), self.at)
            f = {r["label"]:r for r in out["EXAMPLE"]}
            self.assertAlmostEqual(f["1h"]["return_pct"], 12)
            self.assertEqual(f["1w"]["status"], "unknown")


class RelativeCaptureTests(TestCase):
    def test_one_index_pull_allows_missing_and_partial_windows(self):
        candles = bars(date(2025,12,2))[:7]
        last = candles[-1].bar_end
        feed = Mock()
        payload = [[b.bar_start.isoformat(), b.open, b.high, b.low, b.close, b.volume] for b in candles]
        feed.candles.return_value = (payload, last)
        self.assertEqual(market_context(feed, last-INTERVAL, {"instrument_token": 9})["status"], "unknown")
        feed.candles.assert_not_called()
        context = market_context(feed, last, {"instrument_token": 9})
        feed.candles.assert_called_once()
        self.assertEqual(context["status"], "observed")
        self.assertEqual(observed_market(list(map(as_tuple,candles[1:])),9,last,last)["status"], "unknown")
        self.assertEqual(observed_market(list(map(as_tuple,candles)),9,last,last-INTERVAL)["status"], "unknown")

    def test_live_outlier_uses_other_stocks_and_market_availability(self):
        b = bars(date(2025,12,2))[:7]
        cutoff = b[-1].bar_end
        candidate = {"symbol":"X","direction":"resistance","level":120,"distance_bucket":0,
                     "bb_confirmed":False,"rsi_confirmed":False,"distance_fraction":0.01}
        stock = list(map(as_tuple,b))
        peers = [as_tuple(replace(bar, open=100, high=100, low=100, close=100)) for bar in b]
        batches = {"X":(1,stock), "A":(2,peers), "B":(3,peers), "C":(4,peers), "EXDATE":(5,stock)}
        coverage = {s:"outside_rule" for s in batches}
        coverage.update(X="qualified",EXDATE="known_ex_date")
        info = observed_market(peers, 5, cutoff, cutoff)
        d = relative_snapshot([candidate],coverage,batches,cutoff,cutoff,info)
        self.assertEqual(d["qualified"],1)
        self.assertEqual(d["ranked"][0]["peer_count"],3)
        self.assertEqual(d["ranked"][0]["benchmark_return_pct"],0)
        self.assertAlmostEqual(d["ranked"][0]["excess_pp"],600/101)
        self.assertEqual(d["market"]["return_pct"],0)
        d = relative_snapshot([],coverage,batches,cutoff,cutoff,info)
        self.assertEqual(d["qualified"],0)
        self.assertEqual([x["symbol"] for x in d["market_outliers"]], ["X"])
        self.assertIsNone(d["market_outliers"][0]["quarterly_event"])
        info["available_at"] = (cutoff + INTERVAL).isoformat()
        self.assertEqual(relative_snapshot([candidate],coverage,batches,cutoff,cutoff,info)["market"]["status"],"unknown")
        self.assertEqual(relative_view({"as_of":None,"state":"waiting"})["state"],"waiting")

    def test_only_filing_events_observed_by_scan_can_be_shown(self):
        clock = datetime(2025,12,2,12,tzinfo=IST)
        row = {"symbol":"X","quarterly_event":None}
        event = {"symbol":"X","event_date":"2025-12-03","status":"scheduled","source":"synthetic test",
                 "source_url":"https://example.invalid/","available_at":(clock+INTERVAL).isoformat()}
        brief = {"status":"partial","window_start":"2025-12-02","events":[event]}
        source = Mock(return_value=brief)
        add_filing_context([row],clock,source)
        self.assertIsNone(row["quarterly_event"])
        event["available_at"] = clock.isoformat()
        add_filing_context([row],clock,source)
        self.assertEqual(row["quarterly_event"]["status"],"scheduled")

    def test_captured_market_outlier_above_previous_high_without_fade_signal(self):
        day, prior = date(2025,12,2), date(2025,12,1)
        opening = datetime.combine(day, time(9,15), IST)
        cutoff = opening + 21 * INTERVAL
        observed = cutoff + timedelta(seconds=25)
        tokens = {"A":1,"B":2,"C":3,"D":4}
        requests = []
        feed = Mock(denied=False)
        def fetch(token, start, end):
            requests.append(token)
            def row(b, price):
                return [b.bar_start.isoformat(),price,max(price,110),min(price,90),price,100]
            if token == 999:
                return [row(b,100) for b in bars(day)[14:21]], observed
            if start.date() == prior:
                return [row(b,100) for b in bars(prior)], observed
            return [row(b,112 if token == 1 and i == 20 else 100) for i,b in enumerate(bars(day)[:21])], observed
        feed.candles.side_effect = fetch
        actions = {"status":"checked","symbols":[],"observed_at":opening.isoformat()}
        evidence = {"instrument_token":999,"session_date":prior.isoformat(),"completed_bars":75,
                    "available_at":opening.isoformat()}
        with TemporaryDirectory() as tmp, patch("backend.app.universe_capture.now",return_value=observed), \
                patch("backend.app.live_scanner.read_brief",return_value={"status":"not_run"}):
            scan,_ = run_round(feed,tokens,prior,{},opening,actions,Path(tmp)/"test.db",evidence)
        relative = relative_view(scan)
        self.assertEqual(sorted(requests),[1,1,2,2,3,3,4,4,999])
        self.assertEqual(relative["ranked"],[])
        item, = relative["market_outliers"]
        self.assertEqual((item["symbol"],item["stock_return_pct"],item["level"]),("A",12,110))
        self.assertEqual(item["bars"][-1]["close"],112)
        self.assertIsNone(item["quarterly_event"])
        self.assertEqual(item["timeframes"][0]["status"],"available")
