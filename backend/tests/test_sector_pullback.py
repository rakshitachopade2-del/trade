"""Synthetic prices and classifications only. No market or provider data."""

from dataclasses import replace
from datetime import datetime, timedelta
import unittest

from backend.app import sector_pullback as pilot
from backend.app.loader import IST
from backend.app.models import Bar, Eligibility, Instrument


OPEN = datetime(2026, 1, 8, 9, 15, tzinfo=IST)
STEP = timedelta(minutes=5)
SOURCE = "Synthetic fixture"


def stock(name, sector, *closes):
    previous = (100, *closes)
    bars = tuple(
        Bar(name, OPEN + i * STEP, OPEN + (i + 1) * STEP, OPEN + (i + 1) * STEP + timedelta(seconds=2),
            previous[i], max(previous[i], close), min(previous[i], close), close, 100, SOURCE)
        for i, close in enumerate(closes)
    )
    return pilot.Stock(Instrument(name, name, sector, "underlying", OPEN, SOURCE),
                       Eligibility(name, "eligible", OPEN, None, OPEN, SOURCE), bars)


def group(prefix="A", move=3, *, final=None, peers=100):
    return [stock(prefix + "0", prefix, 100, 100 + move, *([final] if final is not None else [])),
            *(stock(prefix + str(i), prefix, 100, 100, *([peers] if final is not None else [])) for i in range(1, 4))]


def snapshot(stocks, minutes=11):
    return pilot.Snapshot(OPEN + timedelta(minutes=minutes), tuple(stocks), OPEN, SOURCE, frozenset())


class PullbackTests(unittest.TestCase):
    def test_ignore_benchmarks_ex_dates_and_ineligible_and_require_three_others(self):
        rows = group(move=1)
        self.assertEqual(pilot.freeze(snapshot(rows)).picks[0].gap_pp, 1)
        last = rows[-1]
        for changed in (
            rows[:-1], rows[:-1] + [replace(last, instrument=replace(last.instrument, kind="benchmark"))],
            rows[:-1] + [replace(last, listing=replace(last.listing, status="unknown"))],
            rows[:-1] + [replace(last, listing=replace(last.listing, effective_from=OPEN + STEP))],
            rows[:-1] + [replace(last, listing=replace(last.listing, effective_to=OPEN + STEP))],
        ):
            self.assertFalse(pilot.freeze(snapshot(changed)).picks)
        self.assertFalse(pilot.freeze(replace(snapshot(rows), ex_dates=frozenset({"A3"}))).picks)

    def test_rank_only_one_per_sector_stable_ties_and_direction(self):
        rows = sum((group(letter) for letter in "FEDCBA"), [])
        rows[1] = stock("F1", "F", 100, 97)
        picks = pilot.freeze(snapshot(rows[::-1])).picks
        self.assertEqual([p.symbol for p in picks], ["F0", "A0", "B0", "C0", "D0"])
        self.assertEqual(picks[0].peers, ("F1", "F2", "F3"))
        self.assertEqual(picks[0].gap_pp, 4)
        # The laggard rose, so a below-peer gap cannot qualify it as a sell-off.
        moves = [101, 103, 103, 103]
        self.assertFalse(pilot.freeze(snapshot([stock(str(i), "X", 100, x) for i, x in enumerate(moves)])).picks)

    def test_both_directions_and_no_credit_for_peers_catching_up_or_crossing(self):
        first = pilot.freeze(snapshot(group() + group("B", -3)))
        for final, peers, expected in (
            (102, 100, ("A0", "B0")), (103, 101, ("B0",)), (104, 102, ("B0",)),
            (102, 99, ("B0",)), (100, 100, ("B0",)), (99, 100, ("B0",)),
        ):
            after = group(final=final, peers=peers) + group("B", -3, final=98) + group("C", 5, final=104)
            result = pilot.review(first, snapshot(after, 19))
            self.assertEqual(result.confirmed, expected)
            self.assertEqual(result.gaps_pp, (final - peers, -2))
            self.assertEqual(result.shortlist.version, pilot.VERSION)

    def test_unavailable_is_distinct_from_skipping(self):
        first = pilot.freeze(snapshot(group()))
        later = group(final=102)
        changed = group(final=102)
        changed[2] = stock("A2", "A", 100, 101, 100)
        other = stock("A2", "Different", 100, 100, 100)
        for value in (snapshot(later, 15), snapshot(later, 20), snapshot(later[:-1], 16),
                      snapshot(changed, 16), snapshot(later[:2] + [other, later[-1]], 16),
                      replace(snapshot(later, 16), ex_dates=frozenset({"A1"}))):
            with self.assertRaises(ValueError):
                pilot.review(first, value)
        with self.assertRaises(ValueError):
            pilot.review(replace(first, picks=()), snapshot(later, 16))

    def test_no_lookahead_or_silent_replacement(self):
        rows = group()
        first = rows[0]
        for item in (snapshot(rows, 9), snapshot(rows, 15), snapshot(group(final=101)), snapshot(rows + rows),
                     replace(snapshot(rows), actions_at=OPEN + 3 * STEP)):
            with self.assertRaises(ValueError):
                pilot.freeze(item)
        late = OPEN + 3 * STEP
        for row in (replace(first, instrument=replace(first.instrument, available_at=late)),
                    replace(first, listing=replace(first.listing, available_at=late)),
                    replace(first, bars=(first.bars[0], replace(first.bars[1], available_at=late))),
                    replace(first, bars=(first.bars[0], replace(first.bars[1], volume=0)))):
            with self.assertRaises(ValueError):
                pilot.freeze(snapshot([row, *rows[1:]]))
