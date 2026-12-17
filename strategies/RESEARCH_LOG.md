# Research checkpoints

Read the **last dated entry** first. Follow the [research runbook](RESEARCH_RUNBOOK.md). This shared file records decisions and where to resume. Detailed observations belong in the permitted private study record. Adding a note here does not register, timestamp or run a forward trial.

Append when evidence, a decision or a blocker changes. For corrections, reference the earlier entry and explain the difference. Preserve unsuccessful experiments. Use unique study IDs and specify the exact version, cohort and unit being counted. If a replay verifies an existing record, count zero new observations.

## Template for the next review

Copy the following to the end. Keep it short and remove unused lines. Use “unknown” for unavailable facts. During a blind trial omit all performance fields until the registered reveal.

```md
## YYYY-MM-DD HH:MM IST — study ID and question
- Type and stage — synthetic, retrospective, forward, or owner-reported. State whether blinded.
- Evidence — rule and evaluator versions, source and revision, permitted record reference, cutoff and last verified session.
- Progress — planned, complete, selective, pending, missing and excluded sessions. Show new and cumulative counts separately.
- Integrity — original commitment verified? Coverage gaps, duplicates, corrections or replay differences?
- After reveal — what happened versus the frozen baseline, per opportunity and per active pick, at the registered costs? Worst day and uncertainty?
- Usefulness — review time, useful charts, missed setups and false alarms, if actually measured.
- Decision and reason — continue unchanged, investigate data, inconclusive, failed, or replicate unchanged.
- Next — one concrete task, its prerequisite and the evidence needed to change the decision.
```

## Private reconstruction checklist

For a permitted study use a stable key such as study, version, cohort, session, window, method and instrument. Follow the ledger's actual uniqueness rule. Store each stage separately so a later outcome cannot change what was known earlier.

| Stage | Fields to preserve privately where permitted |
|---|---|
| Registration | Hypothesis, rule and code digests, data rights and revision, calendar, sample, controls, cost and delay, outcome window, stopping rule and evidence of registration time |
| Observation | Source IDs, dated roster, sector peers, corporate actions, candle ends, receipt times, original news checks, signal as-of and actual publication |
| Decision before reveal | Ordered candidates and exclusions, data quality, competing interpretations, selection or wait, reason, invalidation, confirmed names, original commitment time and receipt |
| Outcome after reveal | Earliest eligible observations under the rule, measured or missing status, fills or no fill, costs, matching controls and break in evidence if any |
| Review | Reconstructed decision versus original, deviations and failures, later evidence labelled separately, review time, evaluator version and next action |

This is a checklist for a future permitted record. Never create a second copy of protected evidence just to complete the checklist. A Markdown timestamp alone cannot prove that a decision preceded an outcome.

## 2026-12-17 10:03 IST — opening research baseline

**Decision — keep the watchlists for observation. No recommendation has qualified.** The foreground viewer is session-only. No new real forward trial was registered, and no new trading observations were added by this review. No evidence of personal profitability or time saved has been supplied.

| Evidence | Verified state | Implication |
|---|---|---|
| [Nine-screen historical comparison](OPENING_RESEARCH.md) · `retrospective-screen-archive-v1` | Read-only verification covered 65 selected sessions from 1 Dec 2025 through 27 Mar 2026, up to 12 stocks, 6,457 overlapping method observations. All 20 populated method/time groups had negative mean underlying returns at both 5 and 10 basis points total cost. | Keep all four periods exploratory. There was no comparable dated sector roster. These results cannot settle the sector hypothesis. The earlier Oct–Nov 2025 studies have also been inspected. |
| [Independent earnings archive](TREND_COMPARISON.md) · `earnings-prior-20-sessions-v1` | Earlier verified study through 30 Apr 2026. 19 of 24 filings usable across three issuers. Higher opening gaps extended in 2 of 4 cases after a rise and 3 of 6 after a fall. | Descriptive only. The sample is small and lacks prior market expectations. |
| [Opening review](COMBINED_ASSESSMENT.md) and [trend exercise](TREND_COMPARISON.md) · synthetic | 33 variants on one fictional morning, 24 comparable. The trend filter cut 12 active cases to 4 without improving the mean per active case. | Software behaviour only. Exclude from market counts. |
| [Pullback pilot](RESEARCH_PLAN.md) · `opening-sector-pullback-v1` and `opening-sector-pullback-study-v1` | **Synthetic only.** Sealed 182 entries, 60 of 60 fictional dates closed. Verified result inconclusive. On fictional 5 Jan the selector kept two at 09:26, confirmed one at 09:31 and scored the original set at 10:06. Actual local writes occurred on 16 Dec. | No real dates enrolled. Leave the sealed exercise intact. No early performance reviews during a future blind trial. |

**Next action** — verify whether a source permits local retention and hypothetical evaluation. See the [unsent support draft](KITE_ACCESS.md). If suitable rights are documented, the next engineering task is a separate real-data adapter with a verified exchange calendar, dated eligibility and sector coverage, reliable receipts, and independent proof of pre-outcome commitments. Test it on a small permitted sample before registering fresh dates. Keep the sealed exercise separate. While permissions are unresolved, the next offline task is to design a small blind usability test with fictional charts. Compare the current top five with five chosen by distance alone. Record time spent, charts reviewed and useful setups identified before reveal. Alternate which list appears first and keep the assessment separate from returns. No new market-data collection is implied.

**Offline verification from the repository root**

```sh
.venv/bin/python -B -m backend.app.pullback_demo
.venv/bin/python -B -m backend.app.pullback_ledger verify --expected-head 90a5258e65e1e2b896a9a6c109874235b2008ce3205168f99a924a9a489fe26a --session 2026-01-05
```

The second command needs the original private synthetic database, receipt and matching source files on this Mac. If they are missing or inconsistent, report the checkpoint as unverifiable on that machine. Do not regenerate it to force a match. The saved digest checks consistency with the recorded copy. It cannot independently prove the historical commitment time.

The following reads the existing verified historical report locally. It cannot create a missing archive.

```sh
.venv/bin/python -B - <<'PY'
from backend.app.screen_archive import summary_for_desk
r = summary_for_desk()
if not r:
    raise SystemExit("No verified private archive here")
rows = [m for p in r["periods"] for m in p["methods"] if m["scored"]]
print(r["version"], r["from"], r["to"], r["sessions"], r["max_stocks"])
print("Observations", sum(m["scored"] for m in rows), "populated groups", len(rows))
for bp in (5, 10):
    print(bp, "bp, groups below zero", sum(m[f"mean_net_{bp}bp_pct"] < 0 for m in rows))
PY
```

## 2026-12-17 10:29 IST — blind-chart-review-v1

**Decision — ready for the owner's first usability review.** No new market evidence, trade, or human review was recorded. The automated clicks checked the software only. The live ranking, price scanner and sealed sector experiment are unchanged.

**Question.** Can the owner find charts worth further inspection faster with the desk's current ordering than with exact distance to the previous high or low alone? This is a subjective attention test. The result says nothing about the later direction of a stock.

**Procedure**

1. Open [Strategy research → Blind review](http://127.0.0.1:8000/desk#strategies/blind). Use a single tab in the same browser. Before starting, decide what would make a chart worth a second look. Apply that same standard throughout.
2. Start a round. Inspect the five miniature charts, open at least one and rate each chart you open. A chart left unopened counts separately from a pass. Revisiting it counts as one open. Decisions can change until the round is locked. The timer includes reading the list and making decisions. Pause before an interruption. Switching away from a visible browser tab also pauses the timer.
3. Lock each round. The comparison appears only after all four rounds. Record active seconds, distinct charts opened, worth a look, passed and unopened for each method. A faster list with fewer useful finds is a trade-off. If the counts are similar, review whether fewer unwanted charts were opened. No single result qualifies a rule.
4. The first review stays in this browser's local storage under `trade:blind-chart-review-v1` if storage is available. Avoid clearing site data mid-test. Use **Save results as JSON** to export a private copy. Keep individual responses out of Git. A practice run switches the assignment on familiar charts and is excluded from first-attempt evidence.

**Design and limits.** The [offline generator](../backend/app/review_fixtures.py) uses the [actual ranking functions](../backend/app/chart_patterns.py) on 32 invented shares, eight per round. The fictional clock is 30 October 2026 at 10:56 IST. All twenty five-minute closes per share were available before this cutoff. Each method ranks the same eligible pool. Both five-name lists share three names in each pool. Only one list per pool is shown to avoid repeated recognition. The order is randomly chosen between ABBA and BAAB so each method appears once in the first half and once in the second. The desk uses distance buckets, Bollinger and RSI confirmations, then exact distance. The baseline uses exact distance alone. Both break ties by symbol.

There are only two different pools per displayed method, with ten names shown per method. Differences in the charts, fatigue, time spent distracted on an open tab and personal preferences can explain the result. The browser hides method labels during review. Someone inspecting the source or inferring the rule from prices could identify the assignment. The fixture deliberately makes the lists differ and has no future bars, outcome labels, brokerage data, model calls or paper entries. The owner’s result has **not yet been observed**.

**Next action.** If the owner provides a first-attempt result, check version, synthetic source, four assignments, round lists, distinct opens, votes and totals against the fixture before interpreting it. Record only a permitted, sanitized summary. If none is available, leave usability unknown. A useful independent follow-up is to predefine a balanced second set of unseen examples with the opposite assignment and a fixed review budget. Keep the separate market study paused until the evidence requirements in the preceding checkpoint are met.
