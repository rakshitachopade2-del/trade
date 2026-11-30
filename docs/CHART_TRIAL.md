# First historical stock-chart trial

## Protocol fixed before evaluating later candles

Use five NSE cash equities selected before examining outcomes: HDFCBANK, ICICIBANK, INFY, RELIANCE and TCS. Check stock-options membership against the 30 September 2025 NSE derivatives archive. Use 1–10 October for input checks and prior-session context. Reserve 13–24 October 2025 for evaluation. Freeze the rule, comparison, times and outcome below before opening holdout results. This is a small retrospective test of chart prioritisation.

- Use five-minute cash candles. At 11:01, 12:01, 13:01 and 14:01 IST, use only bars ending by the hour, with an explicit reconstruction assumption of one minute from bar end to availability. Original feed receipt times and later vendor corrections are unknown. Require the previous trading session to be regular and complete, plus contiguous current-session history from 09:15 through the cutoff. Skip shortened sessions and their following session. Exclude a symbol on a known ex-date so yesterday's levels do not cross the event. Make exclusions before scoring.
- Freeze the previous regular session's low and high as support and resistance. A close must be inside that range, within 25% of its width from the nearer level, and closer than the preceding close on the same side. Group candidates by distance in 10%-of-range bands. Within each group, prefer a touch of the corresponding outer 20-close Bollinger Band (two population standard deviations), then a 14-change simple-average RSI of at most 30 at support or at least 70 at resistance, then smaller exact distance and symbol. The comparison uses the same candidate set sorted by exact distance, then symbol.
- At each scan save the eligible, qualified candidates, their evidence, coverage, full order and comparison order. Evaluate the first chart in each list. Allow time for manual review by skipping the first five-minute bar after the cutoff. Use the next six bars, a 30-minute window. Count a revisit only if the observed low and high of a bar bracket the preselected level. Missing outcome bars yield an unknown label and retain the original shortlist. A visit measures attention timing. It gives no information about an option contract's return.
- Report scans with a candidate, scorable top picks, level visits for both methods, and how often the two methods selected different stocks. A repeated pick can represent the same market move. The five large stocks, brief holdout and reconstructed timing limit generalisation. A further test needs a new untouched period, a wider dated universe and forward-captured receipt times.

## Second period fixed after the first test

The October ledger contained no scans with competing candidates. Before inspecting November outcomes, extend to 3–21 November 2025 and add AXISBANK, SBIN, ITC, LT, BHARTIARTL, MARUTI and HINDUNILVR to the original five. Use the 31 October cash session as initial context. Retain the October rule, cutoffs, ranking and scoring. Use the same dated-membership and corporate-action checks. Report this follow-up separately, including the number of competing candidates and the paired outcomes on scans where the first choice actually changed.

On the pre-period price check, the archive's 31 October ITC open, high and low failed to match NSE's figures. Before scoring, exclude any name whose comparison day open, high or low differs from the exchange or is missing. Keep these names in the coverage counts. Eleven of the twelve November names and all five October names passed. The archive does not specify its upstream feed or adjustment policy. Intraday volume differs from the official daily total and the rule uses price only. [October comparison](https://archives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_20251010_F_0000.csv.zip) · [November comparison](https://archives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_20251031_F_0000.csv.zip)

## Observed results

| Evaluation | Stocks checked / price-qualified | Scans | Scans with candidates | Scans with competing charts | First choice changed | First choice revisited level, with indicators | First choice revisited level, distance only |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 13–24 October 2025 | 5 / 5 | 28 | 8 | 0 | 0 | 3 of 8 | 3 of 8 |
| 3–21 November 2025 | 12 / 11 | 56 | 41 | 21 | 3 | 22 of 41 | 23 of 41 |

In November the two methods disagreed three times. On one scan only the distance-based pick revisited its level. On a second scan both did, and on the third neither did. These observations give little basis for increasing the influence of the indicators. The trial measures whether a chart reached a level worth watching. A reversal, useful notification for the user, and return after trading costs each require their own evaluation.

Each pinned minute extract was aggregated into five-minute bars using five consecutive constituent minutes. The private manifests contain timestamps, hashes and aggregation details. The original feed's availability at each simulated scan is unknown. The two reference dates provide limited price corroboration. The cohort is a small selected group and the trial used four scans per regular session. [Minute archive and dataset card](https://huggingface.co/datasets/BharathPESU/nifty50-1min-data/tree/fdad5c0686232eb49cf3f0036c575f67630bf744) · [September eligibility evidence](https://archives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_20250930_F_0000.csv.zip) · [October eligibility evidence](https://archives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_20251030_F_0000.csv.zip)

## Local replay

In the local dashboard, open **Historical replay** or append `/history` to the Vite address. Choose the study period, session and scan time. For each ranked stock, inspect the five-minute price chart, the previous session's level and the indicator readings before selecting **Reveal next 30 minutes**. The reveal includes the five-minute review delay and marks the subsequent scoring window. Period-wide results are available within the reveal. Both cohorts use a locally stored minute archive; browsing makes zero Kite calls.

The raw extracts, exchange cross-checks, manifests, blind ledgers, scored reports and figures live under the Git-ignored `private-data/`. The October directory is `chart-pilot` and November is `chart-november`. Run from the workspace root with the local inputs present.

```sh
python3 -m backend.app.chart_trial --directory private-data/chart-november --cohort november --blind
python3 -m backend.app.chart_trial --directory private-data/chart-november --cohort november
```

The first command produces the as-of rankings. The second adds future outcomes in a separate list. The two outputs share a SHA-256 digest over the ranked scans. A report records its input hashes and excludes a symbol if its pre-period open, high or low fails the reference check. Results remain offline in this pilot.

## Comparing methods at five-minute intervals

The local Strategy research page uses the same two selected cash-stock cohorts described above. Each immutable comparison uses identical evaluation dates, eligibility checks, price quality and timing across the two methods. The full-cadence experiment predefines completed bar ends from 10:55 to 15:30 IST at five-minute intervals to match the live rule's warm-up. Archive receipts are modeled at bar end plus one minute. The original four-scan schedule remains available in the saved revisions.

**Support & resistance** applies the original level, Bollinger and RSI ranking. **Relative moves** calculates each eligible stock's six-interval close-to-close return (seven five-minute closes). The historical reference is the equal-weight return of the other covered cohort stocks, with at least three peers. A support approach qualifies at a relative gap of −1 percentage point or less, and a resistance approach qualifies at +1 percentage point or more. Rank qualifiers by absolute relative move and then level priority. No historical sector or broad-market index was supplied. Reasons for the price moves and contemporaneous comprehensive news coverage are unknown.

The independent outlier list records up to five stocks whose absolute gap reaches the same one-percentage-point threshold, including those outside the prior session's range. Both scored methodologies use the same review delay and six-bar outcome window. A signed move is the underlying's open-to-close percentage change in the direction a reversal would take, upward at support and downward at resistance.

| Exploratory period | Scan stops | Nonempty level shortlists | Scorable first picks | Level revisits | Mean signed cash move | Relative setups |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| October 2025 | 392 | 134 | 111 | 36 | +0.0162% | 0 |
| November 2025 | 784 | 582 | 504 | 236 | −0.0023% | 0 |

Together the 716 first picks cover 125 distinct stock/session pairs. Overlapping windows recur for the same market move. Of the 716, 101 had incomplete same-session forward data and remain unscored. No scan produced a qualifying relative setup, so its performance and a paired difference are unknown. The four raw relative outlier observations all involved SBIN on 4 November 2025. At one of those scans SBIN had already closed above its previous high, so the level-approach rule did not qualify it.

The comparison reuses both previously explored samples. A fresh period or forward paper observations should precede any decision to use a rule. For a new experiment, record its hypothesis, baseline, version and cutoff before inspecting the outcomes. Test one change at a time and retain periods with zero signals. A sector-adjusted hypothesis needs dated sector membership, aligned sector prices, and a training period long enough to estimate usual stock-specific moves. Fundamental context should use filing publication/receipt dates and retain restatements. Contract profitability requires actual contract quotes and costs.
