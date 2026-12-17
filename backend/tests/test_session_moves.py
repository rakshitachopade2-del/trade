"""Synthetic in-memory chart rounds. No archive, API or market data."""

from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

from backend.app import live_scanner as live, session_moves
from backend.app.loader import IST

OPEN = datetime(2026, 12, 17, 9, 15, tzinfo=IST)
PRIOR = OPEN - timedelta(days=1)
SECTOR = dict(as_of=OPEN.isoformat(), source_sha256="synthetic", sectors=dict.fromkeys("ABCD", "Synthetic"))


def bars(start, prices):
    result = []
    for a, b in zip(prices, prices[1:]):
        end = start + live.INTERVAL
        result.append((start.isoformat(), end.isoformat(), a, max(a, b), min(a, b), b, 10))
        start = end
    return result


def example(count=7, *, opening=102, checked=True, delay=5):
    end = OPEN + count * live.INTERVAL
    seen = end + timedelta(seconds=delay)
    clock = live.timestamp(seen)
    batches, priors = {}, {}
    for token, name in enumerate("ABCDE", start=1):
        prices = [opening, 102, 102, 103, 103, 103, 104, 104.04] if name == "A" else [100] * 8
        batches[name] = token, bars(OPEN, prices[:count + 1])
        priors[name] = token, OPEN.isoformat(), bars(PRIOR, [100] * 76)
    receipts = dict.fromkeys(batches, clock)
    reference = dict(session_date=PRIOR.date().isoformat(), completed_bars=75, available_at=OPEN.isoformat(),
                     first_start=PRIOR.isoformat(), last_end=PRIOR.replace(hour=15, minute=30).isoformat())
    actions = dict(status="checked" if checked else "unavailable", symbols=[], observed_at=OPEN.isoformat())
    market = dict(status="observed", name="Synthetic benchmark", return_pct=0, first_close=100, last_close=100,
                  bar_end=end.isoformat(), available_at=clock)
    with patch.object(live, "read_brief", return_value={"status": "not_run"}):
        scan, _ = live.assemble_snapshot(end, seen, PRIOR.date(), OPEN, dict.fromkeys(batches, "warming_up"),
                                         [], receipts, actions, batches, reference, market_context=market)
    return scan, dict(batches=batches, receipts=receipts, priors=priors, roster=SECTOR)


class SessionMovesTests(unittest.TestCase):
    def test_gap_rolling_and_reconstructed_opening_are_distinct(self):
        scan, data = example()
        with patch("sqlite3.connect", side_effect=AssertionError("No database reads")):
            opening = session_moves.enrich(scan, **data)
        windows = opening["windows"]
        self.assertEqual(windows["gap"]["sector_top"][0]["sector_excess_pp"], 2)
        result = windows["first_15"]
        self.assertEqual(result["as_of"], scan["as_of"])
        self.assertEqual(result["end"], OPEN.replace(minute=30).isoformat())
        self.assertIn("later", result["message"])
        self.assertEqual(result["stock_top"][0]["end_price"], 103)
        self.assertEqual(windows["since_open"]["sector_top"][0]["stock_return_pct"], 2)
        relative = scan["relative_moves"]
        self.assertEqual(relative["sector_coverage"]["status"], "partial")
        self.assertEqual(relative["sector_coverage"]["compared"], 4)
        row, = relative["sector_outliers"]
        self.assertEqual((row["symbol"], row["sector_excess_pp"], row["sector_peer_count"]), ("A", 2, 3))
        self.assertEqual((row["direction"], row["level"], len(row["bars"])), ("resistance", 100, 7))
        self.assertEqual(relative["market_outliers"][0]["sector_excess_pp"], 2)
        json.dumps([scan, opening], allow_nan=False)

    def test_freezes_first_observation_and_ignores_future_or_other_date(self):
        early, inputs = example(2)
        waiting = session_moves.enrich(early, **inputs)["windows"]["first_15"]
        self.assertEqual(waiting["status"], "waiting")
        first, inputs = example(3)
        original = session_moves.enrich(first, **inputs, first_15=waiting)["windows"]["first_15"]
        self.assertEqual(original["status"], "available")
        later, data = example(opening=99)
        result = session_moves.enrich(later, **data, first_15=original)["windows"]
        self.assertEqual(result["first_15"], original)
        self.assertEqual(result["since_open"]["stock_top"][0]["start_price"], 99)
        for invalid in (dict(original, as_of=OPEN.replace(hour=12).isoformat()),
                        dict(original, end=PRIOR.replace(minute=30).isoformat())):
            fresh = session_moves.enrich(later, **data, first_15=invalid)["windows"]["first_15"]
            self.assertEqual(fresh["as_of"], later["as_of"])

    def test_dated_membership_and_incomplete_windows(self):
        scan, data = example()
        scan["corporate_actions"]["symbols"] = ["D"]
        data["receipts"]["C"] = OPEN.replace(hour=12).isoformat()
        data["batches"]["E"][1].pop(2)
        windows = session_moves.enrich(scan, **data)["windows"]
        self.assertEqual(windows["since_open"]["total"], 2)
        self.assertEqual(windows["since_open"]["compared"], 0)
        self.assertEqual(scan["relative_moves"]["sector_outliers"], [])
        data["receipts"]["A"] = OPEN.replace(hour=12).isoformat()
        session_moves.enrich(scan, **data)
        self.assertEqual(scan["relative_moves"]["market_outliers"], [])
        scan["universe_observed_at"] = OPEN.replace(hour=12).isoformat()
        with self.assertRaises(ValueError):
            session_moves.enrich(scan, **data)

    def test_missing_prior_or_sector_list_preserves_raw_list(self):
        scan, data = example()
        data["roster"] = dict(SECTOR, as_of=OPEN.replace(hour=12).isoformat())
        token, receipt, prior = data["priors"]["A"]
        data["priors"]["A"] = token, OPEN.replace(hour=12).isoformat(), prior
        data["priors"]["B"] = token, receipt, prior
        data["priors"]["C"] = 3, receipt, prior[:-1]
        windows = session_moves.enrich(scan, **data)["windows"]
        self.assertEqual(windows["gap"]["total"], 2)
        self.assertEqual(windows["since_open"]["total"], 5)
        self.assertIsNone(windows["since_open"]["sector_as_of"])
        self.assertEqual(scan["relative_moves"]["sector_coverage"]["status"], "unavailable")
        self.assertIsNone(scan["relative_moves"]["market_outliers"][0]["sector_excess_pp"])

    def test_stale_or_missing_action_check_withholds_opening(self):
        for scan, data in (example(checked=False), example(delay=300)):
            windows = session_moves.enrich(scan, **data)["windows"]
            self.assertTrue(all(w["status"] == "unavailable" for w in windows.values()))
