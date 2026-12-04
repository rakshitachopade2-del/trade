import copy
import unittest
from datetime import timedelta

from backend.app.ideas import fingerprint as fpr
from backend.tests.ideas_fixtures import at

LONG = {"verdict": "long", "entry": {"zone": [100.0, 101.0]}, "stop": 98.0, "targets": [106.0]}


def pack(price=100.5, atr=2.0, news_kind="no_match", filing=None, level=None, cutoff=at(11, 0)):
    return {"setup": "C_trend_pullback", "data_cutoff": cutoff.isoformat(),
            "today": {"last_price": {"value": price}}, "indicators": {"atr14_daily": {"value": atr}},
            "results": {"value": {"id": filing} if filing else None},
            "news": {"value": {"kind": news_kind, "item": None}},
            "levels": {"scanner_level": level}, "candidate_checks": {"level_side": "support"}}


def fp(p, previous=None):
    return fpr.fingerprint(p, playbook_version="playbook-v1", previous=previous)


class FingerprintTest(unittest.TestCase):
    def test_price_inside_the_same_half_atr_bucket_keeps_the_fingerprint(self):
        self.assertEqual(fp(pack(price=100.6)), fp(pack(price=101.4)))  # Both round to 101 (0.5 ATR = 1.0).
        self.assertNotEqual(fp(pack(price=100.4)), fp(pack(price=101.6)))

    def test_each_section_6_input_changes_it(self):
        base = fp(pack())
        changed = [pack(news_kind="specific"), pack(filing="new-filing"), pack(level=99.0),
                   pack(cutoff=at(11, 0) + timedelta(days=3))]
        for other in changed:
            self.assertNotEqual(base, fp(other))
        self.assertNotEqual(base, fpr.fingerprint(pack(), playbook_version="playbook-v2"))

    def test_zone_state_against_the_previous_verdict(self):
        self.assertEqual(fpr.zone_state(100.5, LONG), "inside_entry")
        self.assertEqual(fpr.zone_state(97.0, LONG), "past_stop")
        self.assertEqual(fpr.zone_state(107.0, LONG), "past_target")
        self.assertNotEqual(fp(pack(price=100.5), LONG), fp(pack(price=100.5)))


class RerunTest(unittest.TestCase):
    def previous(self, verdict=LONG, minutes_ago=10, fingerprint="abc", status="ok"):
        return {"fingerprint": fingerprint, "status": status, "output": copy.deepcopy(verdict),
                "finished_at": (at(11, 0) - timedelta(minutes=minutes_ago)).isoformat()}

    def test_rules(self):
        now = at(11, 0)
        self.assertEqual(fpr.should_rerun(None, "abc", now), (True, "No analysis for this stock today."))
        self.assertTrue(fpr.should_rerun(self.previous(), "xyz", now)[0])
        self.assertTrue(fpr.should_rerun(self.previous(), "abc", now, recheck=True)[0])
        self.assertEqual(fpr.should_rerun(self.previous(), "abc", now, price=100.5, atr=2.0),
                         (False, "Inputs unchanged."))
        old = self.previous(minutes_ago=61)
        self.assertTrue(fpr.should_rerun(old, "abc", now, price=99.5, atr=2.0)[0])   # Within 0.5 ATR of the zone.
        self.assertFalse(fpr.should_rerun(old, "abc", now, price=96.0, atr=2.0)[0])  # Far from the zone.

    def test_unchanged_no_trade_is_never_rerun_that_day(self):
        no_trade = self.previous(verdict={"verdict": "no_trade"}, minutes_ago=300)
        self.assertEqual(fpr.should_rerun(no_trade, "abc", at(11, 0), price=100.5, atr=2.0),
                         (False, "No trade, inputs unchanged."))

    def test_failed_analysis_waits_an_hour(self):
        self.assertFalse(fpr.should_rerun(self.previous(status="analysis_failed", verdict=None), "abc", at(11, 0))[0])
        self.assertTrue(fpr.should_rerun(self.previous(status="analysis_failed", verdict=None, minutes_ago=61),
                                         "abc", at(11, 0))[0])


if __name__ == "__main__":
    unittest.main()
