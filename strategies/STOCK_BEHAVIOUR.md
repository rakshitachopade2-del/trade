# Is this move unusual for this stock?

**16 December 2026 · Private research · All times IST**

Two separate pages answer different questions. Open the HTML files directly on this Mac. Each runs offline. Neither changes the live shortlist or places orders.

| Question | Where to look | Evidence |
|---|---|---|
| Is the move since 09:15 large for this stock and its sector? | [Compare two opening profiles](../artifacts/desk/stock-behaviour/index.html) | **Synthetic exercise.** Four fictional shares, 60 planned prior dates and a review at 09:31. |
| After quarterly results, did the first session close farther away from the previous close or move back toward it? | [Inspect the quarterly archive](../artifacts/desk/earnings-gaps/index.html) | **Historical daily observations.** Eight filings each for HDFC Bank, Infosys and TCS. |

The first page starts at the **opening price**. The second measures the **gap into the open** from the previous close and the change through the day's close. A daily bar cannot show when a turn happened or whether it was visible by 09:30.

## Try the opening comparison

**All numbers in this section are fictional.** Keep Steady Works and Swift Circuits selected. Both climbed 3% between 09:15 and 09:30. The dashed line marks a 3% move on both charts. The bars count prior openings of each size in either direction.

| Measure | Steady Works | Swift Circuits |
|---|---:|---:|
| Prior openings at least 3% in either direction | 1 of 60 | 16 of 60 |
| Median absolute opening move | 0.36% | 2.07% |
| 90th percentile of opening size | 0.79% | 3.59% |
| Average move of the other eligible sector stocks | +0.20% | +2.60% |
| Stock minus peers | +2.80 pp | +0.40 pp |
| Prior increases between 2.25% and 3.75% | 3 | 12 |
| Opposite / same direction / little change in the later window | 1 / 1 / 1 | 4 / 5 / 3 |

The first chart stands out on both comparisons. It is a useful example of where to spend attention. Even its three similar mornings ended three different ways. The second stock rose with most of its sector. A large percentage by itself does not settle the direction of the next move.

- **Sector context** shows how much the peers moved, their count and how closely the stock and peers moved together on earlier mornings. One percentage point (pp) is the difference between 3% and 2%.
- **After similar moves** counts earlier mornings in the same direction and size range. The next window starts at 09:35, leaving time after the opening review. An opposite move of 0.25% counts even if the original increase was 3%. A reversal here can be partial.
- **Quarterly results** distinguishes a verified result, a completed search that found no result and missing coverage. A board meeting notice cannot establish that results are out. A search for results says nothing about other news. Small release counts are displayed so a single event is visible as a single observation.
- Change one selector to **Falling Star** for a decline. Change the other to **New Leaf** for only eight earlier openings. Its histogram still shows those eight, but the usual range, volatility and correlation remain unavailable.

### How the profile is calculated

[Opening profile code](../backend/app/stock_behaviour.py) uses `stock-opening-behaviour-v1`. The [fictional generator](../backend/app/behaviour_examples.py) uses simulated weekdays and prices. It provides no real evidence about a particular company.

1. Take exactly 60 scheduled prior sessions and the review date. A missing date stays in the coverage denominator. Never substitute an older day. A real run would need an independently verified, dated exchange calendar and roster. Each review is frozen between 09:30 and 09:34 inclusive.
2. Require a dated corporate-action check, underlying identity, options eligibility effective from the open through the review and evidence available by that review. Omit ex-date stocks. For 09:15–09:30 use three consecutive completed five-minute candles from one source with positive volume and valid prices, each received by the review. Use the earliest available version for each boundary. Reject conflicting first receipts. Compute the percentage change from the first open to the last close.
3. Calculate the median of absolute changes, nearest-rank 90th percentile and sample standard deviation of signed changes with at least 20 prior observations. Only a size strictly above that percentile gets flagged. Count ties when showing how often a move was at least as large. Today's opening never enters its own reference history.
4. Rebuild each date's sector group from that date's evidence. Subtract the equal-weight mean of at least three other eligible, measured stocks in the same broad sector. Without that group the sector gap stays unknown. Pearson correlation needs 20 paired observations and variation on both sides. A changing group or a broad sector can hide differences between close competitors.
5. Match nonzero prior moves in the same direction between 75% and 125% of today's size, inclusive, using exact price ratios. Count signed changes from the 09:35 open to the 10:05 close using six five-minute bars received by 10:10. Changes under 0.25% in magnitude count as little change. Missing outcomes stay outside all three outcome categories. Today's later prices are ignored.
6. Check for published quarterly results from the preceding registered 15:30 close through 09:30, including overnight and weekend releases. Both publication and availability must precede or equal the relevant cutoffs. Coverage needs an identifiable source and timely check. The first planned date lacks a preceding calendar entry, so its result status stays unknown. Unknowns are excluded from both group medians. This comparison does not match on news, volume or market regime.

The 60-session lookback, 20-observation minimum, matching band and movement thresholds are research choices. They have not been validated as trading filters. The interactive page has no live data adapter.

## What actually happened after quarterly results?

**Historical daily observations.** Select a company name in the [private results page](../artifacts/desk/earnings-gaps/index.html) to inspect each release and first eligible trading session. The fiscal quarters run from March 2024 through December 2025. The announcements occurred from April 2024 through January 2026. The [original earnings study](EARNINGS_REACTIONS.md) explains how filings, dated options eligibility, corporate actions and exchange sessions were checked.

| Company | Measured | Small opening gap | Extended | Little change | Partly retraced | Fully retraced | Unmeasured |
|---|---:|---:|---:|---:|---:|---:|---:|
| HDFC Bank | 7 of 8 | 0 | 3 | 1 | 0 | 3 | 1 |
| Infosys | 8 of 8 | 0 | 4 | 0 | 2 | 2 | 0 |
| TCS | 8 of 8 | 2 | 4 | 1 | 0 | 1 | 0 |
| Total | 23 of 24 | 2 | 11 | 2 | 2 | 6 | 1 |

Of 21 measurable openings at least 0.25% away from the prior close, 11 extended the gap, 6 retraced it fully, 2 partly retraced it and 2 changed little from the open. HDFC Bank alone split evenly between three extensions and three full retracements, with one little-changed session. Its 22 January 2025 release came during trading. The daily bar includes movement before that filing, so this event remains unmeasured.

The [daily classification](../backend/app/earnings_behaviour.py) uses `earnings-gap-at-first-close-v1`. It applies the following tests in order to unrounded changes.

1. Missing first-session evidence is unmeasured. Never substitute day two.
2. A gap under 0.25% in absolute size is small, regardless of later movement.
3. A close at or through the prior close fully retraces the gap. An intraday touch without that finish does not qualify.
4. For the remaining gaps, less than 0.25% movement from the open to the close counts as little change. A larger or equal change in the original direction extends the gap. Movement in the opposite direction partly retraces it.

These are retrospective categories chosen after the original daily study. Only three companies are represented, with up to eight observations each. There is no matched comparison with ordinary days. A result announcement may coincide with other events. These counts establish neither causation nor an advantage from trading in either direction. They give no option returns or contract execution evidence.

## Reproduce both pages locally

Run from the repository root with the existing Python environment, Node and frontend dependencies. The default build uses only fictional inputs. The second build requires the original private study. Keep its HTML and per-quarter output private.

```sh
.venv/bin/python -B -m backend.app.behaviour_demo
.venv/bin/python -B -m backend.app.behaviour_demo --json
node frontend/build-behaviour.mjs

.venv/bin/python -B -m backend.app.earnings_behaviour --as-of 2026-12-16T09:31:00+05:30
node frontend/build-behaviour.mjs --earnings --as-of 2026-12-16T09:31:00+05:30
```

The first JSON includes per-session data sources, receipts, peers and follow-up windows. The daily command reads `private-data/earnings/brief.sqlite3` in read-only mode. It checks both input hashes in `private-data/earnings-reaction/`, verifies the saved study ID and recomputes its events and summaries. The source study `three-company-eight-quarter-v1` uses `quarterly-cash-reaction-v1`, with a data cutoff of 30 April 2026 at 23:59:59 and a local save time of 30 November 2026 at 03:03:07 IST. The archive must have been available by the requested time. Reproduction checks consistency with the local files. It cannot independently authenticate the original sources or recreate a real-time feed.

**Next research question.** On previously unseen dates, does an unusually large opening for the stock help distinguish what happens after a sector outlier, compared with a sector outlier alone? Freeze both comparisons before receiving later candles. Use the same eligible stocks, dates and observation times, track missing outcomes and separate verified announcements from unknown news coverage. Resolve [permitted data use](KITE_ACCESS.md) or use an independently licensed source before starting that trial. The existing [opening study](RESEARCH_PLAN.md) and its sealed record stay unchanged.
