# How to read a large opening move

**Synthetic exercise · 16 December 2026 · All times IST**

[Open the combined assessment on this Mac](../artifacts/desk/combined-assessment/index.html). It works offline. All 11 scenarios use fictional companies, price paths, filings, receipt times, memberships and calendars. They illustrate different possible mornings. The live movers, rankings, alerts and paper tests keep their existing rules.

The question at 09:31 is **which explanation should I investigate first?** The desk can point to a possible reversal, a possible continuation or a reason to wait. Each answer includes evidence and a check that might weaken the explanation. None estimates the probability of a profitable trade.

## Try three comparisons

1. **Choose scenarios 1 and 2.** Steady Works opens at 100, closes at 103 at 09:25 and falls to 102 by 09:30. The prior high was 102.50. The gap to its peers narrows from +2.90 to +1.80 percentage points. In the first version a meeting notice only gives a date, and the desk highlights the rejection of resistance. In the second version the same chart has a quarterly filing published at 09:20 and seen at 09:25. The desk asks you to review the filing. It cannot say what size of move the results justify.
2. **Compare scenarios 3, 4 and 5 with the first.** In order, the news search has gaps, the index swings sharply before finishing flat, and a different stock has a history of larger openings. Each change alone produces a reason to wait. Use the four time buttons to compare the stock, its other sector members and the market. These buttons move the chart cursor. The assessment always uses the complete first 15 minutes.
3. **Compare scenarios 7 and 8.** Both stocks finish 4% above the open. Only the first keeps pulling further away from the sector. In scenario 7, press **Reveal 10:56 check**. The later close is back below the previous high. This is a deliberately constructed counterexample to the continuation hypothesis. Scenario 9 mirrors the break lower. The later measurements cannot rewrite the original assessment.

Scenario 6 tests a recovery above support. Scenario 10 has only eight previous observations. Scenario 11 lacks an on-time prior range and the twentieth intraday candle. Unknown values stay visible.

## The decision rule

[combined-opening-review-v1](../backend/app/combined_assessment.py) uses separate, checkable conditions. The thresholds are experimental choices. There is no fitted score or vote between indicators.

| Evidence | Requirement at the review |
|---|---|
| Selection at 09:26 | Use the [existing selector](RESEARCH_PLAN.md#one-new-hypothesis) on the first two completed candles. Keep a maximum of five eligible underlying stocks, one per sector. The stock must be moving in the direction of a gap of at least 1 percentage point against the equal-weight average of at least three other stocks. Freeze names and peers. |
| Review at 09:31 | The 09:30 close and its receipt must both be available. Keep the stock on the same side of its open. A changed earlier candle, ineligible underlying, missing frozen peer or contradictory source record invalidates the input. A late new peer cannot replace an original peer. |
| Support and resistance | Start strictly inside the prior session's range. Require the 09:25 close strictly above the previous high or below the previous low. A touch alone is unresolved. The example uses a dated 09:15–15:30 aggregate received by the review. A real adapter would need the correct regular session boundary for that stock and date. |
| [Stock history](STOCK_BEHAVIOUR.md) | Compare the absolute 09:15–09:30 move with the same stock over the previous 60 planned sessions. Require at least 20 usable openings and a size strictly above the nearest-rank 90th percentile. The current session and subsequent returns do not contribute to the reference. |
| [News](OPENING_NEWS.md) | Use only company evidence published and received by the cutoff. Require complete checks of the four fictional sources covering the 72-hour lookback through the end of the price window. A specific or uncertain report prompts separate review. A meeting notice, price recap or lack of a timely match cannot establish the cause. |
| [Market conditions](OPENING_CONDITIONS.md) | Use an independent index, with its own candles and receipt times. The index never enters the stock's sector average. |

**Investigate a reversal.** The 09:30 close returns strictly inside the prior range. The stock itself turns and its gap to the frozen peers shrinks without crossing or reaching zero. The absolute peer average is below 0.50%. The index is sideways, with an absolute net change of at most 0.20% and a high-to-low range of at most 0.50% of its opening price.

**Investigate continuation.** The 09:30 close extends beyond the 09:25 close and the original sector gap widens in the same direction. The peers average at least 0.50% in that direction. At least two thirds move that way by 0.25% or more. The index trends in the same direction with at least 0.40% net movement and a net distance of at least 65% of the total distance across the three steps.

**Wait for more evidence.** The required inputs or conditions are missing or conflict. The price chart and any known evidence remain available for inspection. The underlying feed and eligibility checks can also reject structurally invalid snapshots before a review is published.

**Separate 10:56 check.** The opening has three of the 20 consecutive five-minute closes used here. The later view rechecks the opening inputs and requires the remaining 17 candles through 10:55, received by 10:56. It shows the close, the average of 20 closes plus and minus two population standard deviations, and Cutler RSI over the last 14 changes. The computation uses [the desk's existing indicators](../backend/app/ideas/evidence.py). The offline page includes both checkpoints in its file. The earlier Python function has no input for the later path.

## Before testing on real sessions

The [news timing audit](OPENING_NEWS.md) found only two comparable dates out of four. Neither established continuous coverage. Under the strict rule those two checks would produce **Wait** regardless of the chart. Assuming complete coverage from a successful RSS request would remove a real uncertainty.

First measure how many openings have all required inputs at each deadline on a permitted dataset. Keep missing coverage separate from a valid decision to wait. Then register a new comparison on unseen dates using the same frozen prices, names, peers and delayed outcome window for the existing sector rule and the combined rule. Report how often each abstains and whether the extra conditions improve on a matched number of selections. Keep the [sealed exercise](RESEARCH_PLAN.md#checking-the-saved-experiment) separate. See the [data-use questions](KITE_ACCESS.md) before adding broker data. A stock chart alone cannot measure an options fill or option return.

## Rebuild and verify

From the repository root, with the local Python environment and frontend dependencies installed, run

```sh
.venv/bin/python -B -m backend.app.combined_demo
.venv/bin/python -B -m backend.app.combined_demo --json
.venv/bin/python -B -m unittest backend.tests.test_combined_assessment -q
node frontend/build-behaviour.mjs --combined
npm --prefix frontend test -- tests/CombinedAssessment.test.tsx
```

The [tests](../backend/tests/test_combined_assessment.py) include 840 controlled combinations of rising and falling paths, exact level touches, market conditions and peer participation. They check the implementation against predefined outcomes. They are software tests of invented inputs and provide no market performance sample.
