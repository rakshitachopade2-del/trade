# What news could explain an opening move?

**16 December 2026 · Private research · Times in IST**

[Open Live moves & news](http://127.0.0.1:8000/desk#moves) and choose **First 15 min → Sector gap**. Click the label in **News & filings** next to a stock. Each expanded row shows what the desk knew at the scan, what changed later, and how recently each source was checked. The price ranking stays fixed when the news changes.

[Open the 16 December first-15-minute capture](http://127.0.0.1:8000/desk?capture_at=2026-12-16T09%3A31%3A31.352618%2B05%3A30&move_window=first_15#moves) on the Mac with the saved scan. All five sector leaders showed **No match in partial search** at the 09:31:31 capture. The last source checks had finished around 09:23:40. The closing minutes of the move were still outside those checks. Treat the cause as unknown.

## Read the price and the evidence together

1. **Choose the right window.** Opening gap covers the prior final continuous candle close to 09:15. Since open covers 09:15 through the most recent completed candle. First 15 min freezes the 09:15–09:30 interval at the first scan that measured it. The capture time can be later. Provisional quotes have no news assessment.
2. **Check the sector gap.** The stock's percentage move minus the average of at least three other measured sector stocks gives the difference in percentage points (pp). Either direction counts. A gap of at least 1 pp prompts a closer look when a specific explanation is missing or disputed. A falling share can still outperform a sector that fell further. Check the signed stock move as well. Missing sector data leaves the size flag off.
3. **Compare publication and first receipt.** A filing available before the window can provide context. A report published partway through the move can only bear on what came after publication. A headline at or after the closing boundary is too late to explain that interval. A timely publication received after the scan belongs to the later review.
4. **Expand Source checks.** The feeds include NSE announcements, NSE integrated financial filings, NDTV Profit and Akashvani Business. Matching is company-specific. The search can miss sector policy, indirect group exposure, other publishers or names the matcher cannot resolve. The price gap itself does not prove an overreaction.
5. **Use Chart & news** to inspect the stock. The stock review has its own time windows. **Last 30 min** still uses the [existing Nifty-based news rule](STRATEGY_STATUS.md#checking-a-possible-catalyst-for-a-live-move). Neither changes the opening ranking.

| What appears | How to interpret it |
|---|---|
| Quarterly filing verified | A dated quarterly filing matched the issuer and review time. The label does not measure surprise or a fair change in price. |
| Company development reported | The lead describes a specific development, such as a reported contract. Read the linked source to check details and scale. |
| Results meeting notice / routine notice | The item gives timing or administrative context. A meeting notice does not establish a reported profit. |
| Price recap only | The story describes the move. It supplies no independent business explanation. |
| Unconfirmed report / later dispute | A claim needs verification. A denial published later cannot explain the earlier price interval. |
| No match in partial search | Some checks were usable, but the full period was unverified. An empty list cannot establish absence of news. |
| News check unavailable | There was no usable current search for this interval. The price row remains visible. |
| No timely match | All configured feeds supplied explicit continuous coverage through the window and no timely company match appeared. Even this only describes those sources. |

## Try a late discovery without a live feed

[Open the interactive fictional exercise](../artifacts/desk/opening-news/index.html). These four profiles use **synthetic stocks, prices, disclosures and source times** from the [stock behaviour exercise](STOCK_BEHAVIOUR.md).

- At **09:31**, Steady Works is up 3%, a 2.80 pp gap to peers. The desk sees a meeting notice. Swift Circuits is also up 3%, only 0.40 pp above peers, with a verified fictional filing.
- Switch to **09:50** and open Steady Works. A fictional order announcement was published at 09:22 and first seen at 09:43. It changes the later explanation. It cannot be used in a 09:31 decision.
- Compare New Leaf. The story was published at 09:35, after the 09:30 window. Falling Star has only a recap. The example never assigns a direction or a reversal probability.

## What the real timing check found

The [offline audit](../backend/app/opening_news_audit.py) counted distinct matched RSS item IDs published from 09:15 inclusive to 09:30 exclusive and already received by each checkpoint. It used dated eligible rosters and the saved version of each item. No broker prices or earnings-study examples enter the count. The totals are across eligible companies, independent of the top-five list. They count feed items, which can cover the same event.

| Saved date | By 09:31 | By 09:50 | Observation |
|---|---:|---:|---|
| 30 Nov 2026 | Unknown | Unknown | No usable roster at either checkpoint |
| 1 Dec 2026 | 1 | 3 | Two additional IDs first seen after 09:31 |
| 14 Dec 2026 | Unknown | Unknown | No usable roster at either checkpoint |
| 16 Dec 2026 | 0 | 0 | Both searches had partial coverage |

Only two dates had comparable observations. Neither had continuous coverage, and both initial checks ended before the final candle. The first date with usable records shows why later evidence needs its own timestamp. The sample cannot estimate normal delays, news impact or trading performance. The checkpoints are fixed for this audit. Production notes use each actual capture time and can also include earlier news or timed quarterly notices.

## Reproduce and verify

The [opening rule](../backend/app/opening_news.py) is `opening-company-context-v1`. It reuses `market-move-catalyst-v3` for company text and timing, with stricter opening coverage and filing checks. It shows **one lead**, prioritizing disputes, then verified quarterly filings and specific reports, then less conclusive evidence. This is a deterministic text classification. A disputed claim need not concern the same event. A misclassified title or an unrelated simultaneous event is possible.

The lookback starts 72 hours before each move's start. A usable feed check must be recent (at most 45 minutes old) and cover part of the relevant search. Complete coverage requires all four sources to report success after or at the window end and explicitly cover the history back to the lookback start. Rolling RSS snapshots alone cannot prove continuity. The current feeds normally give partial coverage. Later reviews consider publications through at most 24 hours after the window. A changed check time alone leaves the finding intact.

From the repository root, the first command builds only the synthetic exercise. The second reads the existing private `private-data/earnings/brief.sqlite3` archive in read-only mode and prints aggregate JSON. Neither command collects prices, polls feeds or calls a model.

```sh
node frontend/build-behaviour.mjs --news
.venv/bin/python -B -m backend.app.opening_news_audit --as-of 2026-12-16T10:00:00+05:30
```

For future experiments, compare sector outliers with and without an at-scan specific development on unseen sessions, holding time and gap size comparable. Keep incomplete searches in their own group. Never recode the original observation with later information. Resolve [permitted data use](KITE_ACCESS.md) before expanding collection or scoring. No trading rule has been promoted by this check.
