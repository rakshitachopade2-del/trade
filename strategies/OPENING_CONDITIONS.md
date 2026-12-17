# How to read opening market conditions

**Synthetic exercise · 16 December 2026 · All times IST**

[Open the interactive examples on this Mac](../artifacts/desk/opening-conditions/index.html). The single local HTML file works offline. It contains ten fictional openings and no current prices or trading signals. The live desk and the earlier sealed study are unchanged.

## Try these comparisons first

1. Open **Stock pulls back** and select **09:25**, then **09:30** below the chart. The fictional stock starts 3 percentage points above its peers and ends 2 points above. The share itself turned. The remaining difference is still large.
2. Switch to **Stock keeps climbing**. The same early move now extends to 3.5 points. Only the second stock meets the reversal test. The size of the first jump alone cannot distinguish the two paths.
3. In **Sector moves together**, compare the market with the peer average. Three peers rose together while the market was flat. The stock finishes only 0.1 point above its peers. Its large early difference and its later sector alignment are both visible.
4. Compare **Quiet market** with **Wide swings**. Both finish near the open, with very different paths and ranges.
5. Compare **Opening gap narrows** with **Opening gap closes**. The first chart point is the open. The overnight change appears separately in the table.
6. In **Missing references**, the market and prior closes are unavailable. A valid comparison with the stock's peers remains possible.

The time buttons inspect individual points on the finished chart. The review and table use the completed 09:30 window. The decision was simulated at 09:31. Prices alone cannot establish that a move was an overreaction or that there was no news.

## What the labels measure

The [classifier](../backend/app/market_conditions.py) uses `opening-conditions-v1`. It rechecks the original shortlist and review before adding context. The benchmark is a separate fictional index. Only the first three completed five-minute bars available by the review can enter the comparison. A later revision cannot replace an earlier observation. Missing or conflicting first benchmark observations leave the benchmark unknown. A prior close needs the exact preceding session end supplied with its source and a receipt no later than the review. A real exchange calendar is still required for a future market study.

These thresholds are initial engineering choices for testing. None was calibrated to real prices.

| Question | Rule at 09:30 |
|---|---|
| Is the market directional? | Compare the benchmark with its open. A move of at least 0.40% in either direction must cover at least 65% of the total distance travelled through the three closes. |
| Is it quiet or choppy? | For an absolute net move up to 0.20%, a high–low range of at most 0.50% of the open is sideways. A larger range is choppy. Other paths outside the directional and quiet rules are mixed. |
| Were the swings wide? | Flag a high–low range of at least 1% of the open separately from direction. This is a short-window range measure. It does not estimate option volatility. |
| What happened overnight? | Measure the open relative to the prior close. For gaps of at least 1% in either direction, compare the 09:30 close with both levels. A close at or through the prior close counts as filled. A wick alone cannot close the gap under this definition. |
| Does the stock stand out? | Require a move of at least 0.50%, a difference from peers of at least 1 percentage point and the same sign for both. This is a descriptive outlier at 09:30. The original 09:25 shortlist has its own unchanged rule. |
| Are peers moving together? | Use the frozen set of at least three other eligible stocks in the same broad sector with equal weights. Require the peer mean to move at least 0.50%, the stock to move in the same direction and at least two-thirds of peers to move at least 0.25% in that direction. |
| Sector or market? | After the outlier check, a qualifying peer group at least 0.50 point away from the index gets the sector label. A closer group aligned with an index move of at least 0.40% gets the market label. Other patterns are mixed. Without the index, only independent peer outliers can still be labelled. |

**Partial reversal** uses the original 09:25 outlier shortlist and its original peers. The share itself must turn and the gap must shrink without crossing zero. The signal is a research observation. No future price, headline or return establishes the label.

## How the comparison is tested

The [diagnostic study](../backend/app/condition_study.py) exercises ten different openings six times each. All labels are calculated before the artificial 09:35–10:05 outcomes are constructed. The same opening is paired with varying later paths. The study checks the label digest, decision and score at evaluation. Its labels are held in memory and cannot establish prospective evidence.

- **Market groups** count each completed session once for direction, range and market opening gap, including a valid day with no qualifying stock.
- **Stock groups** split only the original 09:25 picks by their 09:30 peer pattern and opening gap state. A day can contribute to more than one stock group. Do not add the session counts across these rows.
- Each comparison retains the original five equal slots, applying modeled total costs of 10 bp and 5 bp only to included names. The group mean averages daily contributions over days represented in that group. The random reference selects the same count within each day and group in expectation. When all names or none are kept there is no choice to test.
- Results stay hidden while the parent study is open or below its coverage gates. A group with very few dates is descriptive only. No subgroup selects a strategy or alters the parent verdict.

The synthetic run covered 60 sessions, including 24 with a choice between candidates. Six days deliberately had missing benchmark data. These counts check the fixture design. They say nothing about the real frequency or profitability of any pattern. The original sealed example had identical opening paths and lacked prior-close and index inputs. It was never relabelled.

## Reproduce locally

From the repository root, with the project Python environment and frontend dependencies installed, run the following commands.

```sh
.venv/bin/python -B -m backend.app.condition_study
.venv/bin/python -B -m backend.app.condition_study --json
node frontend/build-conditions.mjs
```

The first command prints coverage, the second prints synthetic diagnostics and the third rebuilds the standalone walkthrough under `artifacts/desk/opening-conditions/index.html`. The generated file is ignored by Git. No account, model or network access is needed. Read [Kite access and permission questions](KITE_ACCESS.md) before using any broker data. A future trial would need to register these labels before outcomes and use approved point-in-time evidence on unseen dates.
