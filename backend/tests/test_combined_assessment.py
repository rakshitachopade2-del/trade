"""The synthetic scenarios check mechanics and information cutoffs, never trading performance."""

from dataclasses import replace
from datetime import datetime, timedelta
from itertools import product
import json
import unittest

from backend.app import combined_assessment as rule, combined_demo as demo, condition_examples as paths
from backend.app.sector_pullback import freeze, review

TICK = timedelta(microseconds=1)


class CombinedTests(unittest.TestCase):
    def setUp(self):
        self.data = demo.inputs("reject")
        self.symbol = self.data["symbol"]
        self.review = self.data["decision"]
        self.first = self.review.shortlist.snapshot
        self.last = self.review.snapshot
        self.at = self.last.as_of
        self.refs = self.data["refs"]

    def assess(self, **changes):
        return rule.assess(**(self.data | changes))

    def test_matched_examples_change_only_the_intended_evidence(self):
        rows = {r["id"]: r for r in demo.examples()}
        self.assertEqual(list(rows), list(demo.CASES))
        self.assertNotIn("https:", json.dumps(rows, allow_nan=False))
        for case, row in rows.items():
            self.assertEqual(row["mode"], "synthetic")
            self.assertTrue(all(s.startswith("SYNTHETIC") for s in row["sources"]))
            expected = {"reject": "reversal", "bounce": "reversal",
                        "extend": "continuation", "decline": "continuation"}.get(case, "wait")
            self.assertEqual(row["verdict"], expected, case)
        for case in ("filing", "partial", "choppy", "missing"):
            self.assertEqual(rows[case]["stock"], rows["reject"]["stock"])
        self.assertEqual(rows["filing"]["news"]["lead"]["classification"], "earnings_release")
        self.assertEqual(rows["partial"]["news"]["coverage"], "partial")
        self.assertEqual(rows["new"]["history"]["observed"], 8)
        self.assertIsNone(rows["new"]["history"]["unusual"])
        self.assertFalse(rows["typical"]["history"]["unusual"])
        self.assertIsNone(rows["missing"]["level"])
        self.assertIsNone(rows["missing"]["later"]["indicators"])
        self.assertEqual(rows["extend"]["stock"]["path_pct"], rows["catchup"]["stock"]["path_pct"])
        self.assertNotEqual(rows["extend"]["stock"]["gap_pp"], rows["catchup"]["stock"]["gap_pp"])

    def test_mirrored_paths_including_level_breadth_and_sector_boundaries(self):
        # Independent expectations in integer basis points. Every 09:25 gap clears 1 pp.
        markets = {"trend": (20, 30, 40), "against": (-20, -30, -40), "flat": (0, -20, 20),
                   "rough": (90, -80, 20), "missing": ()}
        groups = [(0, 0, 0), (49, 49, 49), (50, 50, 50), (25, 125, 0),
                  (24, 126, 0), (60, 60, 60), (-50, -50, -50)]
        history = tuple(replace(s, snapshot=replace(s.snapshot, stocks=s.snapshot.stocks[:1]))
                        for s in self.data["history"])
        for sign, second, third, peers, (regime, path) in product(
                (1, -1), (250, 300), (200, 250, 300, 325, 350, 400), groups, markets.items()):
            def bars(symbol, changes):
                prices = [(10000 + sign * d) / 100 for d in changes]
                return paths._bars(symbol, self.last.actions_at, prices)

            moves = [(100, second, third), *((0, 0, peer) for peer in peers)]
            stocks = tuple(replace(s, bars=bars(s.instrument.symbol, p))
                           for s, p in zip(self.last.stocks[:4], moves, strict=True))
            initial = replace(self.first, stocks=tuple(replace(s, bars=s.bars[:2]) for s in stocks))
            decision = review(freeze(initial), replace(self.last, stocks=stocks))
            refs = replace(self.refs, bars=bars(self.refs.benchmark.symbol, path))
            row = self.assess(decision=decision, history=history, refs=refs, items=[])
            gap = 3 * third - sum(peers)
            expected = "wait"
            if second > 250 > third and abs(sum(peers)) < 150 and 0 < gap < 3 * second and regime == "flat":
                expected = "reversal"
            if (third > second > 250 and gap > 3 * second and sum(peers) >= 150
                    and sum(x >= 25 for x in peers) >= 2 and regime == "trend"):
                expected = "continuation"
            self.assertEqual(row["verdict"], expected, (sign, second, third, peers, regime))

    def test_future_information_and_input_order_cannot_change_an_opening(self):
        original = self.assess()
        event = demo.inputs("filing")["items"][-1]
        late = self.at + TICK
        filing = dict(event, first_seen_at=late.isoformat())
        check = dict(self.data["checks"][0], checked_at=late.isoformat(), status="error")
        index = replace(self.refs.bars[0], high=9999, close=9999, available_at=late)
        prior, = self.data["prior"]
        future = replace(self.data["history"][0], snapshot=replace(self.last, as_of=late))
        actual = self.assess(items=[filing, *self.data["items"]], checks=[check, *reversed(self.data["checks"])],
                             refs=replace(self.refs, bars=(index, *reversed(self.refs.bars))),
                             prior=(replace(prior, high=9999, available_at=late), prior),
                             history=(future, *reversed(self.data["history"])))
        self.assertEqual(actual, original)
        self.assertEqual(self.assess(items=[dict(event, first_seen_at=self.at.isoformat())])["verdict"], "wait")
        self.assertNotIn("later", actual)

    def test_invalid_or_missing_references_do_not_support_a_hypothesis(self):
        prior, = self.data["prior"]
        for changes in ({"prior": ()}, {"prior": (replace(prior, symbol="OTHER"),)},
                        {"prior": (replace(prior, low=float("nan")),)},
                        {"prior": (prior, replace(prior, high=105))}, {"checks": []},
                        {"refs": replace(self.refs, bars=self.refs.bars[:2])},
                        {"history": self.data["history"][-19:]}):
            self.assertEqual(self.assess(**changes)["verdict"], "wait")
        self.assertEqual(self.assess(history=self.data["history"][-20:])["verdict"], "reversal")

    def test_conflicting_source_checks_never_depend_on_order(self):
        checks = self.data["checks"]
        failure = dict(checks[0], status="error")
        for rows in ([failure, *checks], [*checks, failure]):
            with self.assertRaisesRegex(ValueError, "Conflicting news checks"):
                self.assess(checks=rows)

    def test_invalid_peer_cannot_change_comparison(self):
        for change in (dict(volume=True), dict(volume=float("inf")), dict(source=" ")):
            def alter(snap):
                peer = snap.stocks[1]
                bars = (replace(peer.bars[0], **change), *peer.bars[1:])
                return replace(snap, stocks=(snap.stocks[0], replace(peer, bars=bars), *snap.stocks[2:]))
            decision = review(freeze(alter(self.first)), alter(self.last))
            with self.assertRaisesRegex(ValueError, "stock or peer"):
                self.assess(decision=decision)

    def test_peer_added_after_selection_does_not_enter_either_gap(self):
        peer = self.last.stocks[1]
        new = "DEMO_LATER"
        entrant = replace(peer, instrument=replace(peer.instrument, symbol=new),
                          listing=replace(peer.listing, symbol=new), bars=paths._bars(new, self.last.actions_at, (103, 106, 109)))
        decision = review(self.review.shortlist, replace(self.last, stocks=(*self.last.stocks, entrant)))
        self.assertEqual(self.assess(decision=decision), self.assess())

    def test_separate_technical_observation_requires_membership_and_twenty_timely_bars(self):
        extra = demo.later_bars(self.symbol, self.review)
        result = rule.technical_check(self.symbol, self.review, extra)
        self.assertAlmostEqual(result["indicators"]["rsi"], 52.7397260274)
        self.assertAlmostEqual(result["indicators"]["lower_band"], 101.3767685921)
        self.assertAlmostEqual(result["indicators"]["upper_band"], 102.8592314079)
        late = replace(extra[-1], available_at=datetime.fromisoformat(result["as_of"]) + TICK)
        for rows in (extra[:-1], (*extra[:-1], late), (*extra, replace(extra[-1], high=999))):
            self.assertIsNone(rule.technical_check(self.symbol, self.review, rows)["indicators"])
        first = self.last.stocks[0]
        bad = replace(first, listing=replace(first.listing, status="unknown"))
        forged = replace(self.review, snapshot=replace(self.last, stocks=(bad, *self.last.stocks[1:])))
        with self.assertRaises(ValueError):
            rule.technical_check(self.symbol, forged, extra)
