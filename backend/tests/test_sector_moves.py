"""Fictional candles and classifications for the live broad-sector comparison."""

from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from backend.app import live_scanner as live, sector_data, sector_moves
from backend.app.live_relative import observed_market, unknown_market
from backend.app.loader import IST
from backend.app.workspace_catalysts import review_scan


OPEN = datetime(2026, 12, 14, 9, 15, tzinfo=IST)
END = OPEN + 7 * live.INTERVAL
SEEN = END + timedelta(seconds=20)
ROSTER = b"""Symbol,Series,Industry,ISIN Code
A,EQ,Fictional,IN001
B,EQ,Fictional,IN002
C,EQ,Fictional,IN003
D,EQ,Fictional,IN004
OTHER,EQ,Elsewhere,IN005
IGNORED,BE,Fictional,IN006
"""


def bars(opening, count, last=100):
    data = []
    for i in range(count):
        start = opening + i * live.INTERVAL
        price = last if i == count - 1 else 100
        data.append((start.isoformat(), (start + live.INTERVAL).isoformat(), price, price, price, price, 1))
    return data


class SectorTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "prices.sqlite"
        self.enterContext(patch.object(sector_moves, "read_brief", return_value={"status": "not_run"}))
        self.enterContext(patch.object(live, "read_brief", return_value={"status": "not_run"}))

    def capture(self, observed=OPEN, payload=ROSTER):
        return sector_data.ensure_sector_roster(self.path, clock=lambda: observed, fetch=lambda: payload)

    def save_prices(self):
        # A follows the index exactly while its three sector peers gain 1.5%.
        # A must still appear in the sector list. OTHER lacks peers, E lacks a classification.
        prior = OPEN - timedelta(days=3)
        changes = {"A": 0, "B": 1.5, "C": 1.5, "D": 1.5, "OTHER": 3, "E": 4}
        tokens = dict(zip(changes, range(1, len(changes) + 1)))
        live.save_membership(self.path, OPEN.date(), OPEN, tokens)
        observations = {s: (t, bars(OPEN, 7, 100 + changes[s])) for s, t in tokens.items()}
        return live.save_scan(
            self.path, END, SEEN, prior.date(), OPEN, {s: "warming_up" for s in tokens}, [],
            {s: 100 + change for s, change in changes.items()}, {s: live.timestamp(SEEN) for s in tokens},
            {"status": "checked", "observed_at": OPEN.isoformat(), "symbols": []},
            input_batches=observations, market_context=observed_market(bars(OPEN, 7), 77, END, SEEN),
            reference_batches={s: (t, live.timestamp(OPEN), bars(prior, 75)) for s, t in tokens.items()},
        )

    def test_snapshot_only_uses_the_correct_day_and_observation_time(self):
        self.assertTrue(self.capture())
        extra = Mock()
        self.assertTrue(sector_data.ensure_sector_roster(self.path, clock=lambda: SEEN, fetch=extra))
        self.assertFalse(sector_data.ensure_sector_roster(
            self.path, clock=lambda: OPEN.replace(hour=15, minute=30), fetch=extra))
        extra.assert_not_called()
        self.assertIsNone(sector_data.roster_at(self.path, OPEN - timedelta(seconds=1)))
        self.assertIsNone(sector_data.roster_at(self.path, OPEN + timedelta(days=1)))
        self.assertNotIn("IGNORED", sector_data.roster_at(self.path, OPEN)["sectors"])

    def test_missing_damaged_or_late_reference_keeps_nifty_list(self):
        scan = self.save_prices()
        self.assertFalse(self.capture(payload=ROSTER + b"A,EQ,Ambiguous,IN007\n"))
        self.assertTrue(self.capture(SEEN + timedelta(seconds=1)))
        late = sector_moves.with_sector_moves(self.path, scan)["relative_moves"]
        self.assertEqual(late["sector_coverage"]["status"], "unavailable")
        self.assertIsNone(late["market_outliers"][0]["sector_excess_pp"])
        explicit = sector_moves.with_sector_moves(self.path, scan, classification_cutoff=SEEN + live.INTERVAL)
        self.assertEqual(explicit["relative_moves"]["sector_coverage"]["compared"], 4)
        with closing(sqlite3.connect(self.path.with_suffix(".sectors.sqlite3"))) as db, db:
            db.execute("UPDATE sector_rosters SET sha256='altered'")
        self.assertFalse(self.capture(SEEN + live.INTERVAL))
        fallback = sector_moves.with_sector_moves(self.path, scan, classification_cutoff=SEEN + live.INTERVAL)
        self.assertEqual(fallback["relative_moves"]["sector_coverage"]["status"], "unavailable")
        self.assertEqual(fallback["relative_moves"]["market_outliers"][0]["symbol"], "E")

    def test_unclassified_stocks_do_not_form_a_sector_or_block_others(self):
        sectors = sector_data.parse_sectors(ROSTER + b"E,EQ,,IN007\nF,EQ,N/A,IN008\n")
        self.assertEqual(set(sectors), {"A", "B", "C", "D", "OTHER"})

    def test_later_news_review_does_not_add_new_sector_evidence_to_pinned_scan(self):
        scan = self.save_prices()
        self.capture(SEEN + timedelta(seconds=1))
        reviewed = sector_moves.with_sector_moves(self.path, scan, classification_cutoff=SEEN + live.INTERVAL)
        with (patch.object(live, "DATABASE", self.path),
              patch.object(live, "datetime", wraps=datetime) as clock,
              patch("backend.app.workspace_catalysts.database", return_value=self.path.parent / "news.sqlite"),
              patch("backend.app.reanalysis.load_reanalysis", return_value=reviewed) as overlay):
            clock.now.return_value = SEEN + live.INTERVAL
            pinned = live.relative_moves(as_of=SEEN.isoformat(), later_review=True)
            overlay.assert_not_called()
            self.assertEqual(pinned["sector_outliers"], [])
            self.assertEqual(pinned["sector_coverage"]["status"], "unavailable")
            current = live.relative_moves()
            self.assertEqual(current["sector_outliers"][0]["symbol"], "A")
            self.assertEqual(current["sector_coverage"]["compared"], 4)

    def test_all_stocks_before_shortlisting_full_chart_catalyst_and_no_future_corrections(self):
        self.capture()
        scan = self.save_prices()
        with closing(live.open_store(self.path)) as db, db:
            live.save_inputs(db, "A", 1, live.timestamp(SEEN + live.INTERVAL), bars(OPEN, 7, 900))
        result = sector_moves.with_sector_moves(self.path, scan)
        self.assertNotIn("sector_outliers", scan["relative_moves"])
        rel = review_scan(result, path=self.path.parent / "news.sqlite")["relative_moves"]
        self.assertEqual((rel["sector_coverage"]["compared"], rel["sector_coverage"]["total"]), (4, 6))
        self.assertEqual(rel["sector_coverage"]["status"], "partial")
        a, = rel["sector_outliers"]
        self.assertEqual((a["symbol"], a["sector_excess_pp"], a["excess_pp"]), ("A", -1.5, 0))
        self.assertEqual(a["sector_peers"], ["B", "C", "D"])
        self.assertEqual(a["bars"][-1]["close"], 100)
        self.assertEqual((a["direction"], a["level"]), ("support", 100))
        self.assertEqual(a["timeframes"][0]["status"], "available")
        self.assertEqual((a["catalyst"]["symbol"], a["catalyst"]["excess_pp"]), ("A", 0))
        market = {r["symbol"]: r for r in rel["market_outliers"]}
        self.assertNotIn("A", market)
        self.assertEqual(market["OTHER"]["sector_peer_count"], 0)
        self.assertIsNone(market["OTHER"]["sector_return_pct"])
        self.assertIsNone(market["E"]["sector"])
        self.assertEqual(market["B"]["sector_excess_pp"], 0.5)

    def test_threshold_ties_and_missing_nifty(self):
        returns = {s: 0 for s in "ABCDEFGH"}
        returns.update(A=1, B=-1, C=2, D=-2, E=3, F=-3)
        metrics, rows = sector_moves.sector_comparisons(returns, dict.fromkeys(returns, "Demo"), unknown_market())
        self.assertEqual([r["symbol"] for r in rows], ["E", "F", "C", "D", "A"])
        self.assertIsNone(rows[0]["excess_pp"])
        self.assertEqual(metrics["G"]["sector_peer_count"], 7)
        returns = {"A": 1, "B": 0, "C": 0, "D": 0}
        _, exact = sector_moves.sector_comparisons(returns, dict.fromkeys(returns, "Demo"), unknown_market())
        self.assertEqual(exact[0]["sector_excess_pp"], 1)
