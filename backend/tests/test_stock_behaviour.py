"""Fictional same-clock comparisons and observation-boundary regression tests."""

from dataclasses import replace
from datetime import timedelta
import unittest

from backend.app import behaviour_demo, behaviour_examples as ex
from backend.app.stock_behaviour import profiles

STEADY, SWIFT, FALL, NEW = ex.NAMES
SESSIONS = behaviour_demo.example_sessions()
TODAY = SESSIONS[-1]
AS_OF = TODAY.snapshot.as_of
LATE = AS_OF + timedelta(seconds=1)


def edit_stock(session, index=0, **kwargs):
    stocks = list(session.snapshot.stocks)
    stocks[index] = replace(stocks[index], **kwargs)
    return replace(session, snapshot=replace(session.snapshot, stocks=tuple(stocks)))


def with_prices(session, start, end):
    first, middle, last = session.snapshot.stocks[0].bars
    bars = (replace(first, open=start, high=max(start, first.close), low=min(start, first.close)), middle,
            replace(last, close=end, high=max(end, last.open), low=min(end, last.open)))
    return edit_stock(session, bars=bars)


def profile(*sessions, symbol=STEADY, calendar=ex.DAYS, cutoff=AS_OF):
    return profiles([symbol], calendar, sessions or SESSIONS, as_of=cutoff, calendar_source=ex.SOURCE)[0]


class ProfileTests(unittest.TestCase):
    def test_same_move_different_histories_and_sectors(self):
        a, b, c, d = behaviour_demo.examples()
        for p in (a, b, c, d):
            self.assertEqual(p["mode"], "synthetic")
            self.assertEqual(p["calendar_source"], ex.SOURCE)
            self.assertNotIn(p["symbol"], p["current"]["peers"])
            self.assertNotIn("follow", p["current"])
            self.assertTrue(all(r["session"] < ex.DAYS[-1].isoformat() for r in p["observations"]))
            self.assertEqual(sum(p["earnings"][k] for k in ("released", "none_found", "unknown")),
                             p["history"]["observed"])
        self.assertEqual([p["current"]["move_pct"] for p in (a, b, c, d)], [3, 3, -3, 3])
        self.assertEqual([p["current"]["gap_pp"] for p in (a, b, c, d)], [2.8, 0.4, -2.5, 2.3])
        self.assertEqual([p["history"]["unusual"] for p in (a, b, c, d)], [True, False, True, None])
        self.assertEqual([p["history"]["at_least_current"] for p in (a, b)], [1, 16])
        self.assertEqual([p["history"]["p90_abs_pct"] for p in (a, b)], [0.79, 3.59])
        self.assertAlmostEqual(a["history"]["correlation"], 0.440819, places=5)
        self.assertAlmostEqual(b["history"]["correlation"], 0.970777, places=5)
        self.assertEqual(d["history"]["observed"], 8)
        self.assertEqual(d["earnings"]["unknown"], 8)
        self.assertIsNone(d["earnings"]["other_median_abs_pct"])
        for key in ("median_abs_pct", "p90_abs_pct", "std_pct", "correlation"):
            self.assertIsNone(d["history"][key])

    def test_frozen_calendar_no_replacements_or_duplicate_dates(self):
        for dates in (ex.DAYS[1:], ex.DAYS[:-1] + (ex.DAYS[-2],), ex.DAYS[::-1]):
            with self.assertRaises(ValueError):
                profile(calendar=dates)
        with self.assertRaises(ValueError):
            profile(TODAY, TODAY)
        with self.assertRaises(ValueError):
            profile(TODAY, cutoff=AS_OF.replace(tzinfo=None))
        with self.assertRaises(ValueError):
            profile(TODAY, cutoff=AS_OF - timedelta(seconds=1))
        self.assertEqual(profile(TODAY)["history"]["observed"], 0)
        self.assertIsNone(profile(*SESSIONS[-20:])["history"]["unusual"])
        self.assertIsNotNone(profile(*SESSIONS[-21:])["history"]["unusual"])

    def test_current_later_prices_future_snapshot_and_revisions_do_not_change_results(self):
        first, middle, last = TODAY.snapshot.stocks[0].bars
        revision = replace(last, high=150, close=150, available_at=AS_OF)
        future = replace(last, available_at=LATE, source="future")
        current = edit_stock(TODAY, bars=(revision, future, last, first, middle))
        current = replace(current, later=(object(),))
        too_late = replace(TODAY, snapshot=replace(TODAY.snapshot, as_of=LATE))
        self.assertEqual(profile(current, too_late), profile(TODAY))

    def test_invalid_bars_do_not_enter_the_distribution(self):
        old = SESSIONS[4]
        a, b, c = old.snapshot.stocks[0].bars
        for bars in ((a, c), (a, b, replace(c, volume=0)), (a, b, replace(c, high=float("nan"))),
                     (a, b, replace(c, bar_end=old.snapshot.as_of + timedelta(minutes=1))),
                     (a, b, replace(c, available_at=old.snapshot.as_of + timedelta(seconds=1))),
                     (a, b, replace(c, available_at=c.bar_start)), (a, b, replace(c, source="")),
                     (a, b, c, replace(c, volume=101))):
            self.assertEqual(profile(edit_stock(old, bars=bars), TODAY)["history"]["observed"], 0)

    def test_ex_dates_late_membership_and_unverified_peers(self):
        s = TODAY.snapshot
        stock = s.stocks[0]
        for session in (replace(TODAY, snapshot=replace(s, ex_dates=frozenset([STEADY]))),
                        edit_stock(TODAY, listing=replace(stock.listing, available_at=LATE)),
                        edit_stock(TODAY, listing=replace(stock.listing, effective_to=AS_OF)),
                        edit_stock(TODAY, instrument=replace(stock.instrument, kind="index"))):
            with self.assertRaises(ValueError):
                profile(session)
        with self.assertRaises(ValueError):
            profile(replace(TODAY, snapshot=replace(s, actions_at=LATE)))
        old = SESSIONS[3]
        peer = old.snapshot.stocks[1]
        sparse = edit_stock(old, 1, listing=replace(peer.listing, status="unknown"))
        h = profile(*SESSIONS[:3], sparse, *SESSIONS[4:20], TODAY)["history"]
        self.assertEqual((h["observed"], h["paired"], h["correlation"]), (20, 19, None))
        unknown = edit_stock(TODAY, instrument=replace(stock.instrument, sector="Unknown"))
        self.assertIsNone(profile(unknown)["current"]["gap_pp"])

    def test_strict_p90_ties_and_constant_returns(self):
        same = [with_prices(s, 100, 103) for s in SESSIONS[-21:]]
        h = profile(*same)["history"]
        self.assertEqual((h["p90_abs_pct"], h["at_least_current"], h["std_pct"]), (3, 20, 0))
        self.assertFalse(h["unusual"])
        self.assertIsNone(h["correlation"])

    def test_same_direction_matches_include_exact_rational_boundaries(self):
        current = with_prices(TODAY, 208, 216)
        for end, matches in ((214, 1), (218, 1), (213.999, 0), (218.001, 0), (200, 0)):
            row = profile(with_prices(SESSIONS[5], 208, end), current)
            self.assertEqual(row["similar"]["matched"], matches)
        self.assertEqual(profile(with_prices(SESSIONS[5], 100, 100),
                                 with_prices(TODAY, 100, 100))["similar"]["matched"], 0)

    def test_later_windows_are_separate_and_missing_is_not_flat(self):
        for symbol, expected in ((STEADY, (3, 1, 1, 1)), (SWIFT, (12, 4, 5, 3)), (FALL, (4, 2, 1, 1))):
            s = profile(symbol=symbol)["similar"]
            self.assertEqual(tuple(s[k] for k in ("matched", "reversed", "continued", "flat")), expected)
        old = SESSIONS[5]
        first, *rest = old.later
        for later in (tuple(rest), (replace(first, available_at=first.bar_start + timedelta(minutes=36)), *rest),
                      (replace(first, source="other"), *rest)):
            row = profile(replace(old, later=later), TODAY)
            self.assertEqual(row["observations"][0]["follow"], "missing")
            s = row["similar"]
            self.assertEqual((s["matched"], s["measured"], s["flat"]), (1, 0, 0))
        window = profile(old, TODAY)["observations"][0]["later_window"]
        self.assertTrue(window["end"].endswith("10:05:00+05:30"))
        self.assertTrue(window["received_at"].endswith("10:05:02+05:30"))

    def test_only_timely_verified_results_count(self):
        f = TODAY.filings
        release, notice = f.releases
        def status(check, symbol=SWIFT):
            return profile(replace(TODAY, filings=check), symbol=symbol)["current"]["earnings"]
        self.assertEqual(status(f), "released")
        self.assertEqual(status(f, STEADY), "none_found")
        self.assertEqual(status(f, NEW), "unknown")
        self.assertEqual(status(replace(f, releases=(notice, replace(release, available_at=LATE)))), "none_found")
        self.assertEqual(status(replace(f, releases=(replace(release, source=""),))), "unknown")
        self.assertEqual(status(replace(f, previous_close=f.previous_close + timedelta(hours=8))), "unknown")
        self.assertEqual(status(replace(f, checked_at=LATE)), "unknown")
        self.assertEqual(status(replace(f, through=f.through - timedelta(seconds=1))), "unknown")
        self.assertEqual(status(None), "unknown")
        self.assertEqual(profile(TODAY, symbol=SWIFT)["current"]["filings"]["published_at"],
                         release.published_at.isoformat())
