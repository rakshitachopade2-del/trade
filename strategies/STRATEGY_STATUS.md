# Strategy status and research handoff

For ongoing evaluation use the [review procedure](RESEARCH_RUNBOOK.md) and the last dated [research checkpoint](RESEARCH_LOG.md). The strategy descriptions below are background for that review.

**17 December 2026 · [Prior trend and earnings gaps](TREND_COMPARISON.md).** The historical comparison has 19 usable filings out of 24. Five rules were also checked on invented price paths. Neither study warrants a trade recommendation. The [daily scanner](KITE_ACCESS.md) now shows session prices and news without recording new prices or running paper trades. References below to archived reviews, alerts, paper scoring and Trade ideas describe saved-data features. They are paused for current session prices.

**30 November 2026 study snapshot · Stock review update on 14 December · Opening research update on 16 December · India Standard Time (IST)**

**Decision on 16 December.** The [selection audit and next experiment](RESEARCH_PLAN.md) compare kept signals with equal-count random selection by day. They explain why the desk has no winning method to promote and how the offline sector pullback rule will be tested. Read [Kite use and the support draft](KITE_ACCESS.md) before collecting more broker data for paper tests or using the AI tools.

**Combined assessment on 16 December.** The [offline walkthrough and rules](COMBINED_ASSESSMENT.md) use 11 fictional openings to compare a possible reversal, continuation or a reason to wait. The 09:31 review keeps the original peers, checks the previous range, stock history, market path and company evidence. A separate 10:56 indicator check leaves the assessment intact. Continuous news coverage remains unverified on the earlier real sample. No live rankings changed.

**Individual stock behaviour on 16 December.** [Compare two opening profiles and inspect quarterly gaps](STOCK_BEHAVIOUR.md). The 15-minute profiles are fictional. The independent daily archive has 23 measurable first sessions across 24 quarterly releases. Both extensions and retracements occurred. The samples do not support a live ranking change.

**Opening conditions on 16 December.** The [interactive guide and test rules](OPENING_CONDITIONS.md) cover ten fictional scenarios in a separate offline exercise. Market conditions are assigned at review time. No live filter or performance recommendation was added.

**Local record on 16 December.** [Check the saved experiment](RESEARCH_PLAN.md#checking-the-saved-experiment) for the sealed, synthetic 60-session exercise. Replaying all 182 entries reproduced the intended inconclusive decision. Real market use remains inactive for this pilot.

**Offline evaluation update.** [Five synthetic exercises](RESEARCH_PLAN.md#how-to-check-the-evaluator) verified the sector pullback study's decision rules. No real session has been registered for this pilot. [Nifty 50 and Bank Nifty](RESEARCH_PLAN.md#future-track-for-nifty-50-and-bank-nifty) are reserved for separate future studies.

**Latest study.** [Opening moves and strategy comparisons](OPENING_RESEARCH.md) covers four observation windows and nine independently ranked paper strategies. Across 65 previously studied sessions, all 20 populated combinations of method and time averaged below zero after a 0.05% round trip. The historical samples had no comparable sector roster. Follow and fade tests against broad-sector peers run separately on dated scanner captures. No new method has been promoted into the live chart ranking.

[Stock review and kit assessment](STOCK_REVIEW.md) describes the separate on-demand workflow. Manual selections stay outside the historical and prospective scanner studies.

This private research desk helps a trader decide which Indian stock charts to open first. The universe consists of NSE cash equities with dated evidence of listed stock options. A displayed chart and its outcomes refer to the underlying share. The trader examines the chart, decides whether an option contract is suitable, and enters any trade manually in the broker terminal. The number of eligible stocks varies by date.

**The strongest finding concerns attention.** In two separate historical periods, the support-and-resistance shortlist more often contained stocks about to trade at their watched level than the other charts available at the same time. The subsequent price move favored the expected reversal direction relative to the other stocks in one period and went against it in the other. Reading an alert as “open this chart and watch what happens at the level” fits both findings.

**January and March follow-up.** We subsequently tested approaching versus similarly near stocks, filtering a five-minute level signal by the last completed hour, and an opening-range continuation rule. The matched approach produced more revisits in both periods, with only 61 matched pairs. The hourly and continuation alternatives did not meet their directional test criteria. The Overall tab now includes their historical outcomes, directional percentages and hypothetical cost scenarios. [Methods, results and fundamentals requirements](HISTORICAL_METHODS.md)

## What the desk uses

| Method or feature | Place in the desk | Evidence and current use |
| --- | --- | --- |
| Approach to previous-session support or resistance | Chart shortlist and Strategy research → Support & resistance | The main attention filter. Produces up to five charts. Tested on new historical dates. |
| Bollinger Bands and Relative Strength Index (RSI) | Tie-breakers inside that shortlist | Applied only after the level and direction requirements pass. Their ordering rarely changed the first chart in the holdouts. |
| Peer-relative move near a level | Strategy research → Relative moves | Implemented in the scanner and replay. The two new periods produced zero combined setups at full five-minute cadence. Its outcome is unknown. |
| Standalone large move | Relative moves diagnostics | Surfaces an unusual stock for inspection even when it has crossed yesterday’s level. Live and archive comparisons use different reference series, described below. |
| One-hour confirmation and opening-range continuation | Overall → Compare January and March methods | Real-data research comparisons. Neither directional alternative qualified for promotion to a live signal. |
| Quarterly-results calendar | Quarterly results | An independent morning research list. Shows known meetings and releases with sources. A calendar entry carries no directional score. |
| Higher-timeframe candles and alerts | Chart detail and Alerts | Completed candles give context. Saved or automatically identified levels can trigger an in-app watch event. |
| Failed break and opening-range breakout | Prior research and labelled synthetic demo, respectively | The first is an exploratory historical observation. The second demonstrates replay behavior on fictional stocks. Neither supplies the live shortlist. |

The **Overall** tab shows evidence for the methods, including their denominators. Historical replay can be used offline. The 30 November market-hours capture verified opening prices across the full 218-stock universe and exposed a difference in continuous-session hours between the stocks and Nifty. Full-day coverage, alert volume and actual review usefulness remain under study. [Live session record](../docs/STATUS.md#market-open-check-on-30-november)

The **Paper tests** tab follows the first displayed level and market-outlier signals per stock each day. It records simulated returns for both directions and a fade conditioned on the original news. Forward and retrospective records have separate denominators. [Paper protocol and results](PAPER_TESTS.md)

## 1. Support and resistance

**Question.** Which stocks are already moving toward a clearly identifiable price that a person may soon want to inspect?

1. Take the low and high of the **previous complete regular session** as support and resistance. Require a nonzero range, an eligible stock and a continuous sequence of completed cash candles. Use the last 20 five-minute closes of the current regular session. With a 09:15 open, the first possible ranked candle ends at 10:55.
2. The latest close must lie inside the previous range, including its boundaries. Choose the nearer extreme by cash-price distance. At support the latest close must be strictly below the preceding close. At resistance it must be strictly above the preceding close. This uses the last change in close to identify an approach.
3. Divide the distance to the selected level by the width of the previous high–low range. The maximum qualifying distance is **25% of that range**. A close outside the range, a widening or unchanged gap, or a greater distance removes the setup at this scan.
4. Order eligible candidates by distance bands of **under 10%, 10% to under 20%, and 20% through 25%** of the range. Within each band, prefer a Bollinger confirmation, then an RSI confirmation, then the smallest exact distance fraction, then the stock symbol alphabetically. Show the first five or however many qualify. An empty list is a valid result.

**Bollinger confirmation.** The center is the simple mean of the latest 20 closes. The bands are two population standard deviations above and below it. A close at or below the lower band confirms a support approach. A close at or above the upper band confirms a resistance approach.

**RSI confirmation.** The desk uses Cutler RSI with 14 equally weighted close-to-close changes. It computes 100 × mean gain ÷ (mean gain + mean loss), using loss magnitudes and assigning 50 when both are zero. A value of **30 or below** confirms support and **70 or above** confirms resistance. Different smoothing in chart software can produce a different RSI reading.

The indicator readings explain ordering among qualifying charts. A stock can appear with neither confirmation. A stock far from the level cannot enter solely through an extreme RSI or Bollinger reading. The live rule `cash-level-review-live-v2` keeps the archive level calculation and applies dated continuous cash trading hours when validating the prior high and low. [Level and indicator calculations](../backend/app/chart_patterns.py) · [Live scan and coverage](../backend/app/live_scanner.py)

## 2. Relative moves and the overreaction hypothesis

**Question.** Is a stock approaching support after unusually weak performance against its peers, or approaching resistance after unusually strong performance? “Overreaction” names the hypothesis. The measurement establishes a return gap, whose cause remains unknown.

- Compute the 30-minute percentage change between the first and last of seven consecutive five-minute closing prices. From that return subtract the equal-weight mean return of at least **three other eligible stocks** with sufficient data at the same time. Each stock is excluded from its own reference. The difference is expressed in percentage points.
- The combined rule requires the support-and-resistance setup above. At support, the stock must underperform its peers by **at least 1 percentage point**. At resistance, it must outperform by **at least 1 percentage point**. Sort by the size of that qualifying gap and then by the regular level priority. Display up to five. Rule version `peer-relative-level-approach-v1`. [Peer calculation](../backend/app/relative_moves.py)
- The **standalone outlier list** looks for an absolute gap of at least 1 percentage point regardless of the level setup. In archived studies its reference is the other covered study stocks. Live, the default list compares against at least three other eligible stocks in the same broad sector. A separate list compares with the **Nifty 50** at the same cutoff. The live **combined rule** continues to use the other eligible stocks in that scan. Historical peers represent the selected cohort across industries. The historical value of narrower peer matching remains open. The live news screen is described below. [Live benchmark logic](../backend/app/live_relative.py)

For example, the November replay flagged SBIN after it rose markedly more than its peers and had already closed above the previous high. The outlier list picked up the divergence. The inside-range requirement kept the combined reversal shortlist empty. A quarterly filing already known at a live scan may be displayed alongside an outlier. An empty filing field leaves the catalyst unknown. [Archived example and timing](../docs/CHART_TRIAL.md#comparing-methods-at-five-minute-intervals)

### Checking a possible catalyst for a live move

Open **Live moves & news** to see the latest movers and their news side by side. Every price-selected row stays visible in its original order. For **Opening gap**, **Since open** and **First 15 min**, [the opening news guide](OPENING_NEWS.md) explains how to inspect the leading item, when the desk saw it and why a large sector gap can remain unresolved. The opening rule uses a one-point sector gap. Quote previews have no news labels.

The following rules apply to **Last 30 min**. This older news check uses the same 30-minute Nifty-relative measure even on rows ranked by their peers. A rising price over this window alone does not establish that a support bounce occurred.

- For each stock, check issuer-linked disclosures and business news from the 72 hours preceding the starting close through the ending close. A quarterly release, an upcoming results meeting and a story describing the price move have distinct labels. Specific developments such as a reported contract award supply a possible explanation. A report during the move can speak only to the portion after publication. A post-move report is identified separately.
- A rising share with no timely match in the checked sources is highlighted for inspection. The label uses the stock’s own 30-minute return. A positive gap versus a falling Nifty alone does not establish that the share rose. The dashboard shows missing coverage and separates reports discovered after the original scan. News impact describes the potential business significance of the report. Its contribution to the observed price change remains unknown. [Open the live view on this Mac](http://127.0.0.1:8000/desk#moves)
- The **2.0 percentage-point** threshold uses the unrounded absolute difference between stock and Nifty returns. If it is reached and the only substantive timely items are routine or general, flag the stock for manual review. The desk distinguishes full coverage of its configured feeds from a tentative flag on incomplete history. An empty search, a disputed claim or a missing benchmark supplies no size flag. Every judgment includes the source checks and evidence on which it depends.
- Open **At scan** for the information known at the original price observation. **Later review** shows subsequently discovered evidence. Pin the capture and the review to reproduce both. The normal scanner refreshes four public feeds at 15-minute intervals. It also uses verified timestamped quarterly notices in the local morning brief. Public feeds roll over and issuer matching can miss sector policy, group companies and news outside these publishers.
- This first version measures the size of the price move and the specificity of the available reporting. It has no calibrated estimate of fair repricing or reversal likelihood. A prospective evaluation should freeze each first flag, compare stock returns over fixed future horizons with similarly sized moves, and group repeat observations of one event. The historical peer/level studies below did not test this news filter. [Decision rules](../backend/app/move_catalyst.py) · [Source collection](../backend/app/catalyst_sources.py)

On **30 November 2026**, the desk flagged a large PI Industries move relative to Nifty. When the original scan completed at 10:02:52, the desk had no news-feed receipts. At 10:08:07 the desk individually verified a Friday filing listing December investor meetings. The 10:09:12 review flagged a large move with routine evidence and incomplete news history. The filing did not quantify a business change that could explain the size. [Company filing on NSE](https://nsearchives.nseindia.com/corporate/PIIND_27112026165513_Intimation-_Investor_call_26112026.pdf)

## 3. How a watch turns into an alert

The five-minute shortlist is a fresh ranking each round. An alert records a change in a watch’s state. The live scanner evaluates **all qualifying stocks** for scanner alerts, including stocks ranked below the five shown. It records an initial qualifying approach and suppresses repeats while the watch stays active. Moving away beyond the approach zone can rearm it. A changed RSI or a rank shuffle alone does not trigger a new notification.

The trader can also save a symbol, a price and a support or resistance direction. A manual watch uses a tolerance of **0.25% of the manually entered price**. This is distinct from the scanner’s **25% of the preceding session’s range**. Consecutive verified closes can establish a crossing if price jumps across the zone. Alerts carry the observed time, candle end, price, level, direction and source. An incomplete corporate-action check makes structural ranks provisional and suppresses automatic scanner alerts. Fresh prices may still update manual watches. Rule version `cash-watch-zones-v1`. [Watch and rearming logic](../backend/app/workspace_alerts.py)

## 4. What the historical test actually measured

Both study periods and their ranked observations were frozen before scoring either period. The roster was selected earlier and reused without replacing exclusions. It comprised AXISBANK, BHARTIARTL, HDFCBANK, HINDUNILVR, ICICIBANK, INFY, ITC, LT, MARUTI, RELIANCE, SBIN and TCS. It spans multiple industries with substantial bank representation. Option eligibility was checked against dated derivatives archives. The underlying cash data came from a pinned minute archive, aggregated into five-minute candles and checked against pre-period NSE prices. December ITC failed the price check and was excluded. A December HINDUNILVR special session also affected whether its prior level could be used. [Study protocol](../docs/SHORTLIST_TEST.md) · [Replication protocol](../docs/SHORTLIST_REPLICATION.md) · [Data provenance and exclusions](../docs/STATUS.md#shortlist-tests-on-new-dates)

**Two groups at the same time.** Each shortlisted stock had a level fixed before the outcome. Each eligible stock left off the list was assigned its own nearer previous-session extreme, including stocks already outside the range. An exact tie selects support. This control group answers what a person could expect from inspecting an unselected chart at the same moment. A second comparison gives the **same qualifying stocks** to two rankings, the full indicator order and exact distance fraction alone. This isolates whether indicator ordering changed which charts a person would see.

Readers working outside the repository can trace the inputs through the pinned public archive and official NSE cash reports. The NSE checks compared the opening price, high and low on 28 November 2025 and 6 February 2026, the reference sessions immediately before each study window. [Minute archive](https://huggingface.co/datasets/BharathPESU/nifty50-1min-data/tree/fdad5c0686232eb49cf3f0036c575f67630bf744) · [November NSE cash report](https://archives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_20251128_F_0000.csv.zip) · [February NSE cash report](https://archives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_20260206_F_0000.csv.zip)

**Clock and outcomes.** The desk reconstructed every five-minute scan from 10:55 through 15:30. The primary comparison used nine fixed cutoffs, every 30 minutes from 10:55 through 14:55. Archived candle availability was modeled at one minute past candle end. For a 10:55 cutoff, the shortlist would become available at 10:56. The 10:55–11:00 candle was set aside for manual review and the six candles from 11:00 to 11:30 were scored. The next scoring window began at 11:30. The study retained missing outcomes and empty lists.

- **Revisit** means a later scoring candle’s low and high bracket the selected level. It takes one qualifying candle to record a revisit. A stock can reach a level and continue straight through it.
- **Reversal-direction comparison** measures the cash move from the first scoring open to the last scoring close. The favorable direction is up at support and down at resistance. The same direction is applied to comparison stocks for each pick. The reported difference is the shortlisted move less the comparison move. A touch is not required for this measurement.
- Calculate per-scan averages, then average within each contributing session, then weight sessions equally. A paired scan requires complete outcomes for every chart in the two groups. The visit percentages below therefore differ from simple counts divided by the total number of charts.

| Measure | 1–24 December 2025 | 9–27 February 2026 |
| --- | ---: | ---: |
| Trading sessions | 18 | 15 |
| Stocks passing pre-period price check | 11 of 12 | 12 of 12 |
| Scheduled primary scans | 162 | 135 |
| Scans with level candidates / complete comparisons | 127 / 126 | 103 / 103 |
| Scored chart observations, shortlist / other stocks | 251 / 1,096 | 215 / 1,021 |
| Revisit rate, shortlist / other stocks | 34.94% / 16.01% | 38.55% / 13.06% |
| Extra revisits on the shortlist | +18.93 percentage points | +25.49 percentage points |
| Sessions with a positive revisit difference | 17 of 18 | 14 of 15 |
| Reversal-direction stock move above comparison stocks | +0.0225 percentage points | −0.0343 percentage points |
| Primary scans where indicator ordering changed first pick / top-five membership | 4 / 0 | 9 / 0 |
| All five-minute scans / qualifying combined relative setups | 1,008 / 0 | 840 / 0 |
| Stock-days with a standalone peer outlier | 3 | 7 |

**Decision from these results.** Keep the prior-level approach as a chart-review alert. Across 229 matched scans it surfaced 466 chart observations, about two per scan. A price already near a level has less distance to travel, so the higher revisit rate does not establish the extra value of moving toward the level over proximity alone. Indicators changed first place only 13 times across the two periods, with no change in top-five membership at the primary cutoffs. The relative filter produced no qualifying sample to score. Both thresholds remain as recorded. A second calculation reproduced the daily results. [Full results and reproducibility record](../docs/STATUS.md#shortlist-tests-on-new-dates)

**Limits.** Chart observations can recur for the same stock. The 33 sessions cover the chosen cohort and a single observation horizon. Historical feed receipt times were reconstructed, and a reference-day price check cannot establish the data provider’s entire adjustment history. A prospective live session is needed to measure actual delay, repeated alerts and time spent inspecting charts. Nothing in this test estimates option returns, profitability after costs, or the chance a trader will make money. Such a study would need a specified strike, expiry and side, contemporaneous bid/ask quotes and size, a reproducible entry and exit, manual reaction time and costs.

## 5. Earlier evidence and other research inputs

- **Exploratory chart replay.** October and November 2025 were used to develop and explore the methods. Their older four-stop replay contains 84 scan times. The later five-minute replay has 1,176 stops, 716 nonempty level shortlists, 615 scorable first picks and 272 level revisits. Those windows overlap and measure only the first pick. Keep these results separate from the December/February comparison of all shortlisted charts. [Exploratory chart protocol](../docs/CHART_TRIAL.md)
- **First failed break.** A separate retrospective check classified the first breach of each stock’s prior high or low per session and side, according to whether the same candle closed back inside the prior range. Among 72 closes back inside on the earlier dates, 43 occurred on the opening candle. Mean signed subsequent cash movement was +0.0245% in October and −0.0638% in November. The desk has no live entry or alert using this test. [First-breach study](../docs/STATUS.md#exploratory-check-of-first-failed-breaks-on-30-november)
- **Quarterly results.** The manual or one-time scheduled brief checks dated exchange notices for option-eligible issuers, covering today through the next weekday, inclusive. A Friday brief includes Friday through Monday. Meetings, changes and published releases have distinct meanings. Partial coverage is shown explicitly. A separate saved study now pairs 24 filings with consolidated profit and subsequent underlying price moves. Historical analyst expectations, broader financial coverage and predictive scoring remain open. [Calendar requirements](../docs/PROJECT_BRIEF.md#requested-research-shortlists-29-november-2026) · [Earnings study and results](EARNINGS_REACTIONS.md)
- **Higher timeframes.** Available chart details include completed 15-minute, 30-minute, one-hour and four-hour intervals anchored to the regular session, plus the immediately preceding complete calendar week and month. Missing bars, insufficient calendar coverage or an applicable corporate action can leave a reading unknown. These readings help a person interpret the chart and do not change its rank. [Timeframe calculations](../backend/app/chart_context.py)
- **Synthetic opening-range breakout.** The fictional demo tests whether a stock closes above the high of the first three five-minute bars and has gained more since the open than its fictional benchmark. Qualifiers sort by relative return. It checks software handling of time, eligibility and missing inputs. Its generated values supply no market evidence. Rule version `opening-range-v0.1`. [Demo definition](../docs/MILESTONE_1.md)

## Questions worth taking to a researcher

The proximity comparison now has an initial historical result. The other questions below are proposals for fresh tests.

| Research question | Comparison that could answer it |
| --- | --- |
| Does an approaching close add value once distance is held similar? | January and March matched charts by side, distance and scan time. Revisit differences were +6.04 and +10.00 percentage points. The next check is a pre-recorded forward sample. [Matched test](HISTORICAL_METHODS.md) |
| Is relative movement more informative within an industry? | Use dated sector membership and aligned sector prices to compare sector-relative and existing cross-industry peer gaps on the same fresh sessions. |
| Does waiting for a price rejection help? | Predefine one observable confirmation, such as a close back inside after a touch. Give both methods a realistic delay and account for the opportunities lost while waiting. |
| Do opening gaps or scheduled announcements change the result? | Specify the gap or dated news condition before looking at returns. Compare sessions with verified evidence, explicitly retaining unknown news coverage. |
| Does the desk save a person time? | Log forward alert receipt, charts opened, minutes spent and the trader’s judgment before revealing the later candles. Compare with reviewing charts by exact distance alone. |

### Copy into a new AI chat

> I am researching a private watchlist for Indian NSE cash stocks with listed options. My goal is to reduce the number of charts I inspect and understand what happens after price reaches a watched level. Read the rules and findings above. Search public research and cite the original papers or official exchange sources with links. Explain which markets, periods, horizons, samples and costs were actually studied, and how comparable they are to five-minute NSE stock charts.
>
> Give me a short comparison of the indicators and price-action methods that researchers have tested or practitioners publicly document using. For each, describe what triggers it, what outcome it aims to improve, and how much evidence there is that it helps beyond a simpler rule. Identify practitioner accounts as such. Include negative or conflicting findings and give Indian equity evidence priority where available.
>
> Which **one** change to the existing shortlist most deserves a fresh test? Discuss alternatives briefly, then give one falsifiable rule, exact inputs and when each becomes knowable, required data and acquisition cost, a same-time baseline at the same review budget, treatment of event days and missing data, and an outcome and failure criterion fixed in advance. Distinguish evidence about attention, reversal direction and executable option returns. The October through December 2025 and January through March 2026 study windows in this handoff have all been examined. Use untouched dates or a prospective paper study for the next evaluation. State what a negative result or too few qualifying events would teach us.
