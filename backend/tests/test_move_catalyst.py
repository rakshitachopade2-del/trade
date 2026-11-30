"""Synthetic evidence and invented issuer for point-in-time catalyst triage."""

from datetime import datetime, timedelta
import unittest

from backend.app.loader import IST
from backend.app.move_catalyst import assess_catalyst


START = datetime(2026, 11, 30, 9, 20, tzinfo=IST)
END = START + timedelta(minutes=30)
SCAN = END + timedelta(seconds=12)
REVIEW = SCAN + timedelta(minutes=10)


def announcement(title, *, kind="company_filing", published=START, seen=SCAN, **fields):
    return {"id": title, "symbol": "EXAMPLE", "scope": "company", "source": kind, "source_kind": kind,
            "source_label": "Synthetic source", "url": "https://example.invalid/synthetic-item",
            "title": title, "summary": "", "published_at": published.isoformat() if published else None,
            "first_seen_at": seen.isoformat() if seen else None, **fields}


def check(kind, *, status="ok", checked=SCAN, oldest=START-timedelta(days=4), newest=END):
    return {"source": kind, "source_label": "Synthetic source", "source_kind": kind, "status": status,
            "checked_at": checked.isoformat() if checked else None, "oldest_published_at": oldest.isoformat() if oldest else None,
            "latest_published_at": newest.isoformat() if newest else None}


def assess(*items, excess=2.4, coverage=None, **kwargs):
    if coverage is None:
        coverage = [check("company_filing"), check("news")]
    return assess_catalyst("EXAMPLE", START, END, SCAN, excess, items, coverage, **kwargs)


class CatalystTriageTests(unittest.TestCase):
    def test_news_note_for_each_kind_of_timely_report_and_both_move_directions(self):
        for title, expected, impact in (
                ("Example reports quarterly profit", "specific", "Potentially material"),
                ("Example signs a supply contract", "specific", "Potentially material"),
                ("Example holds its investor meeting", "routine", "Limited new information"),
                ("Board to consider quarterly financial results", "routine", "Limited new information"),
                ("Example sector outlook", "routine", "Limited company-specific information"),
                ("Example may sign a contract", "uncertain", "Unknown")):
            with self.subTest(title=title):
                item = announcement("Example Ltd", summary=title)
                note = assess(item)["news_context"]
                self.assertEqual((note["kind"], note["impact"]), (expected, impact))
                self.assertEqual(note["lead"]["summary"], title)
                self.assertEqual(note["lead"]["source_label"], item["source_label"])
                self.assertEqual(note["lead"]["url"], item["url"])
                self.assertEqual(note["lead"]["timing"], "before_move")
                self.assertEqual(note, assess(item, excess=-3)["news_context"])

    def test_no_news_found_requires_a_usable_source_with_overlap(self):
        for checks in ([], [check("news", status="failed")], [check("news", status="stale")],
                       [check("news", oldest=END+timedelta(seconds=1), newest=SCAN)],
                       [check("news", checked=START-timedelta(hours=2), newest=START-timedelta(hours=2))]):
            with self.subTest(checks=checks):
                note = assess(coverage=checks)["news_context"]
                self.assertEqual((note["kind"], note["impact"], note["lead"]), ("unchecked", "Unknown", None))
        for kind, missing in (("company_filing", "Business news"), ("news", "Filing")):
            with self.subTest(kind=kind):
                checked = END-timedelta(minutes=10)
                result = assess(coverage=[check(kind, status="partial", checked=checked, newest=checked)])
                note = result["news_context"]
                self.assertEqual((result["status"], note["kind"]), ("insufficient_coverage", "no_match"))
                self.assertIn(checked.strftime("%H:%M"), note["explanation"])
                self.assertIn(missing + " coverage is missing", note["explanation"])
        self.assertEqual(assess()["news_context"]["label"], "No matching news found")

    def test_news_note_distinguishes_price_commentary_and_reporting_after_the_move(self):
        during = announcement("Example signs an order", published=END-timedelta(minutes=5))
        note = assess(during)["news_context"]
        self.assertIn("during the move", note["explanation"])
        self.assertEqual(note["lead"]["timing"], "during_move")
        recap = announcement("Example shares surge 3%", kind="news", published=END-timedelta(seconds=1))
        after = announcement("Example reports quarterly earnings", published=END)
        self.assertEqual(assess(recap, after)["news_context"]["label"], "Price recap only")
        late = assess(after)["news_context"]
        self.assertEqual((late["kind"], late["label"], late["impact"]), ("no_match", "News published after the move", "Unknown"))
        self.assertEqual(assess(announcement("Example reports quarterly earnings", published=None))["news_context"]["label"],
                         "News timing unverified")

    def test_later_context_uses_full_current_evidence_including_corrections(self):
        release = announcement("Example reports quarterly profit")
        original_and_later = assess(release, review_as_of=REVIEW, review_evidence=[release])
        self.assertEqual(original_and_later["later_review"]["evidence"], [])
        self.assertEqual(original_and_later["news_context"], original_and_later["later_review"]["news_context"])
        denial = announcement("Example retracts its announcement", published=START, seen=REVIEW, id=release["id"])
        corrected = assess(release, review_as_of=REVIEW, review_evidence=[denial])
        self.assertEqual(corrected["news_context"]["lead"]["title"], release["title"])
        self.assertEqual(corrected["later_review"]["news_context"]["lead"]["title"], denial["title"])
        self.assertEqual(corrected["later_review"]["news_context"]["kind"], "uncertain")
        withdrawn = assess(release, review_as_of=REVIEW, review_evidence=[])
        self.assertIsNone(withdrawn["later_review"]["news_context"]["lead"])
        bad_url = assess(announcement("Example reports quarterly profit", url="javascript:alert(0)"))
        self.assertIsNone(bad_url["news_context"]["lead"]["url"])

    def test_announced_quarterly_release_versus_results_meeting(self):
        release = announcement("Example files its quarterly financial results", published=START)
        actual = assess(release)
        self.assertEqual((actual["status"], actual["evidence"][0]["classification"]), ("specific_event", "earnings_release"))
        self.assertIn("by the starting close", actual["reason"])
        for title in ("Board to consider quarterly financial results", "Quarterly results meeting rescheduled"):
            with self.subTest(title=title):
                result = assess(announcement(title))
                self.assertEqual(result["evidence"][0]["classification"], "scheduled_results")
                self.assertEqual(result["review_flag"], "large_move_general_only")

    def test_filing_language_distinguishes_approval_from_a_reprint_or_agenda(self):
        for title, label in (
                ("The board met to consider Q2 results and has approved the financial results", "earnings_release"),
                ("Unaudited financial results for the quarter ended September 30", "earnings_release"),
                ("Intimation of board meeting to discuss Q2 results", "scheduled_results"),
                ("Example will announce quarterly results next week", "scheduled_results"),
                ("Example has not yet released its quarterly results", "unconfirmed"),
                ("Newspaper advertisement: Example submitted Q2 results", "routine")):
            with self.subTest(title=title):
                self.assertEqual(assess(announcement(title))["evidence"][0]["classification"], label)

    def test_routine_filings_have_no_directional_or_magnitude_claim(self):
        routine = announcement("Trading window closure")
        general = announcement("Example: sector outlook", kind="news")
        for excess, flag in [(2, "large_move_general_only"), (-2, "large_move_general_only"), (1.99999, None), (None, None)]:
            with self.subTest(excess=excess):
                result = assess(routine, general, excess=excess)
                self.assertEqual(result["status"], "general_only")
                self.assertEqual(result["review_flag"], flag)
                self.assertEqual(result["threshold_pp"], 2.0)
                self.assertEqual(result["excess_pp"], excess)

    def test_plural_investor_and_analyst_meet_disclosures_are_routine(self):
        for title in ("Example schedules December investor meetings",
                      "Schedule of Analysts or Institutional Investors Meet",
                      "Schedule of institutional investors’ meetings",
                      "Company submitted a schedule of analysts meets"):
            with self.subTest(title=title):
                result = assess(announcement(title), excess=2.62)
                self.assertEqual(result["evidence"][0]["classification"], "routine")
                self.assertEqual(result["review_flag"], "large_move_general_only")

    def test_material_development_during_move_only_explains_remaining_portion(self):
        title = "Example wins a major turbine contract"
        release = announcement(title, kind="news", published=END-timedelta(seconds=1))
        routine = announcement("Investor presentation")
        result = assess(release, routine)
        self.assertEqual(result["evidence"][0]["timing"], "during_move")
        self.assertEqual(result["status"], "specific_event")
        self.assertIn("remaining portion", result["reason"])
        self.assertIsNone(result["review_flag"])

    def test_coverage_is_conservative_for_missing_or_stale_channels(self):
        general = announcement("Example market outlook", kind="news")
        for rows in ([], [check("news")],
                     [check("news"), check("company_filing", status="stale")],
                     [check("news"), check("company_filing", checked=END-timedelta(seconds=1))]):
            with self.subTest(rows=rows):
                result = assess(general, coverage=rows)
                self.assertEqual(result["status"], "insufficient_coverage")
                self.assertIsNone(result["review_flag"])
                self.assertNotEqual(result["coverage_status"], "complete")

    def test_partial_history_with_fresh_complete_feed_checks_has_tentative_flag(self):
        short = [check("news", oldest=START-timedelta(hours=6)), check("company_filing")]
        routine = announcement("Example market outlook", kind="news")
        result = assess(routine, coverage=short)
        self.assertEqual(result["review_flag"], "large_move_partial_general")
        self.assertEqual((result["status"], result["coverage_status"]), ("insufficient_coverage", "partial"))
        self.assertIn("more specific event may exist", result["reason"])
        self.assertIsNone(assess(routine, coverage=short, excess=-1.8)["review_flag"])
        self.assertIsNone(assess(coverage=short)["review_flag"])

    def test_current_coverage_of_both_kinds_with_another_feed_failing_is_tentative(self):
        checks = [check("news"), check("company_filing"), {**check("news", status="failed"), "source": "second-news"}]
        result = assess(announcement("Investor presentation"), coverage=checks)
        self.assertEqual((result["coverage_status"], result["review_flag"]), ("partial", "large_move_partial_general"))

    def test_later_source_correction_or_withdrawal_does_not_change_original(self):
        release = announcement("Example reports quarterly profit")
        corrected = announcement("Example retracts its announcement", published=START, seen=REVIEW, id=release["id"])
        result = assess(release, review_as_of=REVIEW, review_evidence=[corrected])
        self.assertEqual(result["status"], "specific_event")
        self.assertEqual(result["later_review"]["status"], "uncertain")
        self.assertEqual([row["classification"] for row in result["later_review"]["evidence"]], ["conflict"])
        result = assess(release, review_as_of=REVIEW, review_evidence=[])
        self.assertEqual(result["later_review"]["status"], "no_match")
        self.assertEqual(result["later_review"]["evidence"], [])

    def test_specific_event_in_routine_update_suppresses_size_review(self):
        disclosure = announcement("Schedule of investor meetings", summary="The company has won a new equipment order.")
        result = assess(disclosure)
        self.assertEqual(result["status"], "specific_event")
        self.assertIsNone(result["review_flag"])

    def test_signed_contract_and_results_agenda_in_same_item(self):
        title = "Example signs major supply contract; board to consider quarterly financial results"
        swapped = "Board to consider quarterly financial results; Example signs major supply contract"
        for headline, summary in [(title, ""), (swapped, ""), ("Board to consider quarterly financial results", "Example signs major supply contract")]:
            with self.subTest(headline=headline):
                result = assess(announcement(headline, summary=summary))
                self.assertEqual(result["evidence"][0]["classification"], "specific_event")
                self.assertIsNone(result["review_flag"])

    def test_negated_or_prospective_contracts_never_count_as_concrete_events(self):
        for title in ("Investor meeting: Example received no new contracts",
                      "Investor meeting: Example did not sign a major contract",
                      "Investor meeting: Example hasn't signed a contract",
                      "Investor meeting: Example intends to sign a hospital contract",
                      "The contract will be awarded if Example wins a major contract",
                      "Investor meeting: Example plans to secure a contract",
                      "Board to consider quarterly results; Example may win a contract",
                      "Board to consider quarterly results; Example plans to bid for a hospital contract"):
            with self.subTest(title=title):
                result = assess(announcement(title))
                self.assertEqual(result["evidence"][0]["classification"], "unconfirmed")
                self.assertEqual(result["status"], "uncertain")
                self.assertIsNone(result["review_flag"])

    def test_retrospective_feed_must_reach_move_to_support_a_size_flag(self):
        later = END + timedelta(days=10)
        fresh_only = [check(kind, checked=later, oldest=later-timedelta(days=3), newest=later) for kind in ("news", "company_filing")]
        routine = announcement("Investor meeting", seen=later)
        too_old = [check(kind, checked=later, oldest=START-timedelta(days=9), newest=START-timedelta(days=7))
                   for kind in ("news", "company_filing")]
        for rows in (fresh_only, too_old, [fresh_only[0], check("company_filing", checked=later)]):
            with self.subTest(rows=rows):
                result = assess(coverage=[], review_as_of=later, review_coverage=rows, review_evidence=[routine])
                later_result = result["later_review"]
                self.assertEqual(later_result["status"], "insufficient_coverage")
                self.assertIsNone(later_result["review_flag"])
                self.assertEqual(later_result["evidence"][0]["classification"], "routine")

    def test_match_during_missing_coverage_can_still_identify_specific_event(self):
        result = assess(announcement("Government cuts excise duty for Example products", kind="news"), coverage=[])
        self.assertEqual((result["status"], result["coverage_status"]), ("specific_event", "unavailable"))
        self.assertIsNone(result["review_flag"])

    def test_move_end_and_old_news_cannot_explain_the_move(self):
        for published, expected in [(START-timedelta(hours=72), "before_move"),
                                    (START-timedelta(hours=72, seconds=1), "outside_lookback"),
                                    (END, "after_move"), (SCAN, "after_move")]:
            with self.subTest(published=published):
                result = assess(announcement("Company raised guidance", published=published))
                self.assertEqual(result["evidence"][0]["timing"], expected)
                self.assertEqual(result["status"], "specific_event" if expected == "before_move" else "no_match")

    def test_original_cutoff_is_immutable_and_later_research_is_explicit(self):
        old_checks = [check("company_filing", status="failed"), check("news", status="failed")]
        new_checks = [check("company_filing", checked=REVIEW), check("news", checked=REVIEW)]
        release = announcement("Example reports quarterly profit", seen=REVIEW)
        recap = announcement("Example shares gained 3%", kind="news", published=REVIEW, seen=SCAN)
        future = announcement("Example wins a contract", seen=REVIEW+timedelta(seconds=1))
        result = assess(release, recap, future, coverage=old_checks, review_as_of=REVIEW, review_coverage=new_checks)
        self.assertEqual(result["evidence"], [])
        self.assertEqual(result["status"], "insufficient_coverage")
        review = result["later_review"]
        self.assertEqual((review["status"], review["coverage_status"]), ("specific_event", "complete"))
        self.assertEqual({i["timing"] for i in review["evidence"]}, {"before_move", "after_move"})
        self.assertTrue(all(not item["available_at_scan"] for item in review["evidence"]))
        self.assertEqual(result["coverage_status"], "unavailable")
        self.assertEqual({k:v for k,v in result.items() if k != "later_review"},
                         {k:v for k,v in assess(coverage=old_checks).items() if k != "later_review"})

    def test_unknown_or_conflicting_reports_block_general_only_flag(self):
        for title, label in [("Clarification regarding announcement", "unknown"),
                             ("Example may win a contract", "unconfirmed"),
                             ("Example denies winning the hospital contract", "conflict")]:
            with self.subTest(title=title):
                result = assess(announcement("Newspaper advertisement"), announcement(title, kind="news"))
                self.assertEqual(result["status"], "uncertain")
                self.assertIn(label, {row["classification"] for row in result["evidence"]})
                self.assertIsNone(result["review_flag"])
        confirmed = announcement("Example won a turbine contract")
        denial = announcement("Example denies winning the turbine contract")
        self.assertEqual(assess(confirmed, denial)["status"], "uncertain")

    def test_recaps_do_not_become_independent_evidence(self):
        result = assess(announcement("Example shares surge 3% after quarterly earnings", kind="news"))
        self.assertEqual(result["evidence"][0]["classification"], "price_recap")
        self.assertEqual(result["status"], "no_match")
        self.assertIsNone(result["review_flag"])

    def test_broker_opinion_differs_from_a_confirmed_company_development(self):
        opinion = announcement("Example favoured for steady margins, says research house", kind="news")
        self.assertEqual(assess(opinion)["evidence"][0]["classification"], "general")

    def test_price_headline_with_separately_reported_policy_action(self):
        row = announcement("Example shares surge", kind="news", summary="The ministry cut the excise duty on Example's goods.")
        self.assertEqual(assess(row)["status"], "specific_event")

    def test_missing_provenance_or_times_never_become_catalysts(self):
        for fields in ({"published":None}, {"url":"javascript:alert(0)"}, {"source_kind":"unknown"}, {"source":""}):
            with self.subTest(fields=fields):
                self.assertEqual(assess(announcement("Example posts quarterly earnings", **fields))["status"], "uncertain")
        for fields in ({"symbol":"ANOTHER"}, {"scope":"sector"}, {"seen":None}):
            with self.subTest(fields=fields):
                self.assertEqual(assess(announcement("Example posts quarterly earnings", **fields))["evidence"], [])

    def test_future_observation_or_future_coverage_does_not_leak(self):
        later = SCAN+timedelta(seconds=1)
        for release in [announcement("Example posts quarterly earnings", published=later),
                        announcement("Example posts quarterly earnings", seen=later)]:
            self.assertFalse(assess(release)["evidence"])
        result = assess(announcement("Investor presentation"), coverage=[check("company_filing"), check("news", checked=later)])
        self.assertEqual((result["review_flag"], result["coverage_status"]), (None, "partial"))
        self.assertEqual(len(result["coverage"]), 1)

    def test_rejects_invalid_move_or_nonfinite_measure(self):
        with self.assertRaises(ValueError):
            assess(excess=float("nan"))
        with self.assertRaises(ValueError):
            assess(review_as_of=END)
        with self.assertRaises(ValueError):
            assess_catalyst("EXAMPLE", START, START, SCAN, 2.0, [], [])
