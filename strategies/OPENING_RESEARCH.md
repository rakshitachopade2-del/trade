# Opening moves and strategy comparisons

**16 December 2026 · private research desk · Asia/Kolkata**

See the [selection audit](RESEARCH_PLAN.md) for per-kept results and the random comparison by day. The operating instructions below describe existing functionality. [Confirm permitted data uses](KITE_ACCESS.md) before further archiving or hypothetical scoring with Kite.

The two questions are different. **Which shares are moving unusually right now?** is a descriptive screen. **Did a particular rule help on later prices?** needs a paper record made using the information available at the time. The desk keeps those tasks separate. The user reviews the underlying stock, checks the actual contract independently and makes every trading decision manually.

## Finding unusual moves early

Open [Live moves & news](http://127.0.0.1:8000/desk#moves). Use **Jump to movers** to go straight to the rankings. **Sector gap** ranks by absolute difference from peers. **Stock move** ranks by absolute percentage move in the share itself. Choose **Chart & news** to review the evidence pinned to the relevant scan. News can be partial. A gap alone cannot explain the cause of a move.

| Window | Earliest view with a signed-in scanner | What is measured |
| --- | --- | --- |
| Opening gap | Provisional quotes from 09:15, then the first scan after 09:20 | Previous reference to today's opening price. Kite's previous close in the preview can differ from the prior session's last verified continuous five-minute close used for completed scans. |
| Since open | Provisional quotes from 09:15, completed scans from 09:20 | Open to latest fresh quote or completed close. A large overnight gap can coexist with a move in the opposite direction since the open. |
| First 15 min | After the 09:30 scan | Open to close of the first three five-minute candles. The first published scan covering the window fixes its price versions and classification. A late start is labelled. |
| Last 30 min | After the 09:50 scan | The original seven same-session closes span six five-minute intervals. The first possible pair is 09:20 to 09:50. The existing broad-sector and Nifty lists and minimum one-point gap still apply. |

The times describe candle boundaries. Collection and publication take additional time. The early lists show up to five movers without an arbitrary minimum. A separate count says how many gaps reach one percentage point (pp). If a stock rises 3% and the average of the other eligible shares in its broad sector is +1%, the gap is +2 pp. The reference requires at least three other measured stocks, each weighted equally, using the classification available at capture. It is a broad sector, which can include different businesses. It is neither an exchange sector index nor a narrow industry group. An unavailable comparison stays blank. Price-only ranks remain available if the classifications are missing.

### How the quote preview works

Sign in to the regular full-universe scanner before the opening bell. For an early start the scanner prepares the roster from 09:14:30. It attempts one [Kite full-quote batch](https://kite.trade/docs/connect/v3/market-quotes/) roughly every 30 seconds between 09:15 and the first five-minute boundary, up to ten calls for the whole roster. The [quote request limit](https://kite.trade/docs/connect/v3/exceptions/) and 500-instrument batch capacity are respected. The preview uses the existing signed-in session and needs no model. A late login, missing eligibility or action check, oversized roster, or failed quote service can skip it. The completed-candle collector continues independently.

The quote timestamp and last-trade time must fall between today's open and local receipt, with the trade at most 30 seconds old at receipt. Instrument identity is checked, ex-dates are excluded and missing prices stay unknown. A last snapshot can remain visible during the first scan. It is labelled stale after 60 seconds and expires after four minutes or by 09:24. A quote never creates a candle, alert or paper entry. The first full price scan supersedes the preview. Pinned captures only use saved candle scans.

## How to use the paper comparison

Open [Strategy research → Paper tests](http://127.0.0.1:8000/desk#strategies/paper). **Latest paper screen** shows up to five names for the selected method, the direction under test, the reason, and links to the stock report at the original publication. This is a fresh ranking at that capture. Some names will already have appeared earlier in the same window. The comparison below counts only the first appearance.

Choose a sample before comparing time windows.

- **Forward** requires a registered protocol at publication and a local commit of the signal before the simulated entry. The real freeze timestamp is retained even after a restart.
- **Replay** reconstructs earlier scanner publications or signals committed too late for forward testing. Each scan uses its original available input versions. A later news review cannot change a frozen price selection.
- **Historical sample** is a fixed exploratory study over older files, with modeled availability. The sample and membership differ from the full live universe. It has no dated sector roster. It is never merged with either scanner cohort.

Three groups use **candle end time**. The opening group includes 09:20, 09:25 and 09:30. The next group includes 09:35 through 10:00. Later covers subsequent closes. A 09:30 signal can only be acted on later. The end of a group never cuts short its 30-minute observation period.

### Frozen rules

Each screen ranks independently, with symbol as the final tie-breaker. Only a stock's first top-five appearance per method, group and session is recorded. Reanalysis cannot add another copy. Unavailable inputs never count as indicator confirmation. The latest candidate bar must have volume. The underlying must have a verified dated listing in the stock-options universe. The paper study checks for ex-dates and timely complete candles. At the open, technical indicators may use the immediately preceding verified session’s last closes. This includes the price change across the overnight boundary. The existing **Chart shortlist** still waits for 20 closes from the current day.

| Method | Direction under test | Ranking |
| --- | --- | --- |
| Support & resistance | Test a rise when approaching the previous low from inside the range, or a decline when approaching the previous high. Stay inside the nearest outer quarter. Use the opening price as the first candle's comparison. | Smallest distance divided by previous range |
| RSI | Test a rise with Cutler RSI over 14 changes at or below 30 and a decline at or above 70 | Greatest distance from 50 |
| Bollinger Bands | Test a rise at or below the lower band and a decline at or above the upper band, using 20 closes, two population standard deviations and nonzero band width | Largest deviation relative to width |
| Levels + RSI, levels + Bollinger, all three | Require the selected confirmations to agree with the level direction | Closest qualifying approaches |
| Follow and fade sector gaps | Follow the sign of a since-open gap of at least 1 pp, or test the opposite direction on those same names | Largest absolute gap |
| Opening range break | After 09:30, test continuation beyond the high or low of the first three bars | Largest percentage distance beyond the boundary |

The **matched level check** asks a narrower question. Start with the exact same first level picks, times and directions. Take each signal, require RSI, require a band, or require both. A skipped setup stays flat at zero and incurs no cost. The denominator stays fixed, without replacing skipped names. This additional comparison was designed after looking at the historical results. It helps distinguish confirmation from changing which stocks got selected.

### Scoring

The modeled entry is the first five-minute bar opening at least 60 seconds after publication. For example, a scan published at 09:22:44 can first enter at 09:25 and exits at the 09:55 close. Six consecutive completed bars with observed timestamps and positive entry and exit volumes are required. Later corrections cannot replace an already scored outcome. A window still open is pending, an incomplete elapsed window is missing, and one that cannot finish before the stock's continuous close is ineligible.

Returns use the underlying stock's open-to-close move with the chosen sign. A 5 bp or 10 bp total round trip subtracts 0.05 or 0.10 percentage points per active signal. These are sensitivity assumptions. The opposite direction is scored on the identical observations. Staying flat earns zero. The average per signal weights every scored observation equally. The daily mean first averages within each day, then gives each active day one vote. The worst day is the lowest daily mean. Many entries overlap in time and share risk. These figures do not represent portfolio paths, actual fills, option prices or probabilities of future success.

## What the historical sample showed

Four previously studied ranges covered 1–24 December 2025, 5–23 January, 9–27 February and 2–27 March 2026. The 65 selected sessions contained 4,810 five-minute scan times and at most 12 shares before exclusions. The study used the older archives' dated eligibility, price checks, session exclusions and corporate-action records. Candles were assumed available one minute after close. The older derivatives records used modeled availability at the next regular open. All selections were saved before outcome scoring. This is an exploratory reanalysis, with no untouched holdout.

Of 6,560 overlapping first appearances, 6,457 were scored, one was incomplete and 102 could not finish in the session. All 20 populated method and time combinations averaged below zero at the 5 bp cost assumption. Sector methods could not be tested in that sample.

| Selected observation | Scored | Gross mean | After 5 bp | After 10 bp |
| --- | ---: | ---: | ---: | ---: |
| Opening levels | 278 | −0.009% | −0.059% | −0.109% |
| Opening RSI | 354 | −0.043% | −0.093% | −0.143% |
| Opening Bollinger | 434 | −0.036% | −0.086% | −0.136% |
| Opening levels + RSI | 97 | +0.017% | −0.033% | −0.083% |
| Opening all three | 83 | +0.014% | −0.036% | −0.086% |
| Opening range break, 09:35–10:00 | 364 | +0.027% | −0.023% | −0.073% |

On the same 278 opening level signals, requiring RSI kept 82. The net mean per original opportunity moved from −0.0589% to −0.0016% at 5 bp. Skipping more observations reduces costs and exposure. The filtered average still fell below zero. The independently ranked levels + RSI screen above includes replacement names, which explains the different count.

Two opposite-direction controls had a positive average after 5 bp. Neither remained positive after 10 bp. The strongest was the opposite of levels + RSI during 09:35–10:00. Across 102 scored observations it averaged +0.0326% after 5 bp and −0.0174% after 10 bp. At 5 bp it ranged from −0.0566% in December to +0.1442% in March. Choosing this direction after seeing the results would introduce selection bias. Any prospective replication needs an approved source. No screen has been promoted into a trade recommendation.

## Local records and reproducibility

- Since 17 December the daily scanner shows the opening and rolling lists in memory. It leaves the paper worker off and stops by 15:30 IST. Paper tests shows earlier reports. [Data permissions and explanation](KITE_ACCESS.md)
- `private-data/kite/cash-candles.sqlite` holds earlier source prices, memberships, provisional quote summaries and completed scans. `private-data/strategies/paper-tests.screens.sqlite3` contains the separate, versioned comparison protocol, published rankings, immutable first appearances and scores. The original Nifty, level and news trial stays in `paper-tests.sqlite3`.
- `.venv/bin/python -B -m backend.app.screen_archive` requires the four existing private samples and their frozen ledgers. It verifies the inputs and writes immutable signals, outcomes and the combined report to `artifacts/desk/retrospective-screen-archive-v1/`. The desk verifies version and hashes before display. The raw data and ledgers stay outside Git.
- Relevant rules are `opening-quote-preview-v1`, `opening-sector-moves-v1`, `session-screen-comparison-v1`, `matched-level-confirmations-v1` and `cash-paper-open-to-close-30m-v1`. Change the version for a new protocol. Keep the old results separate.
