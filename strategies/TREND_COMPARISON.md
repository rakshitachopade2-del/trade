# Did the stock already move before the news?

**17 December 2026 · Research decision · Keep the current observation lists.** A falling morning in a longer uptrend could be a pullback, the start of a downtrend or an isolated move. Test the alternatives on the same observations and make waiting an explicit choice. The evidence so far cannot distinguish those alternatives reliably.

## Historical observations from the earnings archive

Open [Strategy research → Paper tests](http://127.0.0.1:8000/desk#strategies/paper) and expand **Earnings gaps after a rise or fall**. These counts describe underlying stocks. They do not measure option returns, actual fills or how good the results were.

There were four higher openings after a rising 20-session period. Two extended by the close, one barely changed and one partially retraced. After a falling period, three of six higher openings extended and three fully retraced. Half extended in each group. Only ten events support that comparison, so a difference in how far the other events retraced could easily reflect the particular dates or companies.

| Previous 20 sessions | Opening gap | Events | Extended | Little change | Partly retraced | Fully retraced |
|---|---|---:|---:|---:|---:|---:|
| Rising | Up | 4 | 2 | 1 | 1 | 0 |
| Falling | Up | 6 | 3 | 0 | 0 | 3 |
| Rising | Down | 2 | 1 | 0 | 0 | 1 |
| Falling | Down | 6 | 4 | 1 | 0 | 1 |

One additional opening after a rise had a gap smaller than 0.25% in absolute value. That brings the measured total to **19 of 24 filings**. Three lacked enough prior sessions, one crossed a corporate action, and one in-session release lacked a comparable first session. No later session replaced a missing one.

**How to read the study**

- The [original study](EARNINGS_REACTIONS.md) covers eight releases per company for HDFC Bank, Infosys and TCS. The [counts](../backend/app/earnings_runup.py) use verified copies of NSE quarterly filings, daily stock prices, calendar and corporate actions from that study. Two of the three companies are in IT. Repeated quarters of one issuer are related observations.
- Use 21 scheduled regular closes ending immediately before the eligible opening. Compare the last with the first for the sign of the 20-session change. This is a simple direction test. It cannot tell us whether the stock was unusually expensive or how large the rise was. Each close has reconstructed availability at 23:59:59 IST. The archive was assembled later. This is a retrospective analysis.
- The opening gap compares the first eligible open with the preceding close. A return to or through the preceding close is a full retracement. For the remaining gaps, an absolute open-to-close change below 0.25% is little change. A larger move along the gap extends it and a move against it partially retraces it. The last two cases include exactly 0.25%. A close cannot tell us the order of intraday moves.
- A positive gap does not establish a positive surprise. Testing whether good news was already reflected in the price would require time-stamped expectations from before the release, the actual filing, a comparison with sector and market moves, and many more companies and dates. That information is missing here.

Rule `earnings-prior-20-sessions-v1` uses `earnings-gap-at-first-close-v1` on `three-company-eight-quarter-v1` through 30 April 2026. The report includes the original study digest, source, archive timestamp and observation cutoff. The API returns grouped counts only.

## Synthetic exercise only · Comparing five ways to read the same morning

**All the prices and outcomes in this section are invented.** This is a check that timing, missing data and costs work as intended. It gives no evidence that an indicator or strategy makes money.

Use the [opening walkthrough](COMBINED_ASSESSMENT.md) for the eleven base cases. The [comparison](../backend/app/trend_comparison.py) supplies each opening with a rising, falling or flat daily history. The same dip and possible bounce can now align with an established uptrend, go against a falling trend or have no clear longer-term direction.

1. Freeze the first three five-minute bars by 09:31 IST. The daily context requires all 51 previous scheduled daily closes and their receipt times. A close above both rising 20- and 50-day exponential moving averages is up. A close below both non-rising averages is down. Otherwise the trend is mixed. An unavailable history remains unknown.
2. Compare reversing the opening move, following it, following the prior daily trend, applying the combined review, and requiring both the combined review and prior trend to agree. The combined review uses levels, the stock's own opening history, peers, index path and contemporaneous company evidence. A deliberate wait has zero exposure and cost. Missing evidence cannot become a wait.
3. Only after freezing the decisions, expose the 09:35 open through the 10:05 close. Require six consecutive bars received by 10:10. Charge active directions an illustrative 5 or 10 basis points per round trip. One basis point is 0.01 percentage point.

| Synthetic rule | Active out of 24 comparable variants | Waits |
|---|---:|---:|
| Reverse the opening move | 24 | 0 |
| Follow the opening move | 24 | 0 |
| Follow the prior daily trend | 16 | 8 |
| Combined opening review | 12 | 12 |
| Combined review with trend agreement | 4 | 20 |

Of 33 variants, nine lacked inputs for a fair five-way comparison. Requiring agreement reduced participation. The average outcome per active example stayed identical for the last two rules because each artificial future was reused across three histories. An average that includes waits can improve simply because the rule took fewer losing positions. These are variations on one fictional date.

## What would justify a recommendation?

The existing [research plan](RESEARCH_PLAN.md) sets the standard for a prospective stock study. For a separate trend test, freeze both rules before new observations, compare identical review times, track missing data and abstentions, and test the same number of random selections per day. Measure how much the filter adds per active selection and per opportunity after costs, with uncertainty grouped by session. Require replication on untouched dates. Record changes as new versions, preserving the previous result.

For an option study we would also need a predefined expiry and strike rule, dated lot sizes, executable bid and ask quotes with size, realistic delay and trading charges. A candidate can stay on an observation list while these checks are pending. No rule has qualified for a recommendation. [Kite data use and research permissions](KITE_ACCESS.md)

## Reproduce locally

From the repository root, the first command reads the independent private study. The other two need only the synthetic fixtures. None starts a collector, calls an AI service or places orders.

```sh
.venv/bin/python -B -m backend.app.earnings_runup --as-of 2026-12-17T00:00:00+05:30
.venv/bin/python -B -m backend.app.trend_comparison
.venv/bin/python -B -m backend.app.trend_comparison --json
```
