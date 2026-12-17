"""End-to-end software checks with entirely fictional prices and sessions."""

from contextlib import redirect_stdout
from io import StringIO
import unittest

from backend.app import pullback_demo as demo


class PullbackDemoTests(unittest.TestCase):
    def test_only_the_first_synthetic_riser_turns_before_the_outcomes(self):
        decision = demo._decision(demo.FIRST)
        self.assertEqual([p.symbol for p in decision.shortlist.picks], ["DEMO_A0", "DEMO_B0"])
        self.assertTrue(all(p.gap_pp > 0 for p in decision.shortlist.picks))
        self.assertEqual(decision.confirmed, ("DEMO_A0",))
        bars = tuple(demo._outcomes(demo.FIRST, -12))
        self.assertEqual(len(bars), 12)
        self.assertTrue(all(b.source == demo.SOURCE and b.bar_start > decision.snapshot.as_of for b in bars))

    def test_exceptional_day_cannot_carry_the_other_59(self):
        result = demo.run(demo.ONE_EXCEPTION)
        self.assertEqual(result["mode"], "synthetic")
        self.assertEqual((result["complete"], result["selective"]), (60, 60))
        cash = result["primary_10bp"]["paired"]["cash"]
        self.assertAlmostEqual(cash["mean_pp"], 0.02)
        self.assertAlmostEqual(cash["without_best_pp"], -0.02)
        self.assertIn("cash:best_day", result["reasons"])
        self.assertEqual(result["status"], "failed")

    def test_cli_labels_every_case_and_only_positive_control_reaches_replication(self):
        output = StringIO()
        with redirect_stdout(output):
            demo.main()
        lines = output.getvalue().splitlines()
        self.assertIn("SYNTHETIC", lines[0])
        self.assertIn("Software checks only", lines[1])
        expected = ("in_progress", "failed", "failed", "inconclusive", "replication_required")
        for line, status in zip(lines[2:], expected, strict=True):
            self.assertTrue(line.startswith("SYNTHETIC"))
            self.assertIn(f"expected {status} · actual {status}", line)
