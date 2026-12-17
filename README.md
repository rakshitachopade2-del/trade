# Trade — research desk

A local research foundation for an Indian stock-options decision-support app. Built with React, TypeScript, CSS modules and Python/FastAPI.

For a shareable explanation of the app, its current strategies and what the tests found, start with the [research desk overview](strategies/README.md) and [strategy status](strategies/STRATEGY_STATUS.md).

To resume research in a new chat, read the [review procedure](strategies/RESEARCH_RUNBOOK.md) and the last dated [research checkpoint](strategies/RESEARCH_LOG.md). Claude Code imports the procedure through [CLAUDE.md](CLAUDE.md). The checkpoint distinguishes verified findings from work that still needs data.

## Open the private research desk

On this Mac, double-click [Open Research Desk.command](Open%20Research%20Desk.command). It opens the dashboard at `http://127.0.0.1:8000/desk`. Keep the server's Terminal open while using the dashboard. After editing the frontend, run `npm --prefix frontend run build` to update this version. Use Vite below for development.

### Starting, stopping and checking the desk

**17 December · Current scanner.** Use [Live moves & news](http://127.0.0.1:8000/desk#moves) for the opening and sector comparisons, or [Chart shortlist](http://127.0.0.1:8000/desk#charts) after twenty completed five-minute candles. Prices stay in memory. A late start can show earlier candles, with the actual later time the scanner saw them. The [Kite usage note](strategies/KITE_ACCESS.md) explains why new price archives and paper scoring are off. The saved stock review, alerts and Trade ideas workflows described below are paused during a live session. The news check and quarterly brief are independent.

1. **Start the scanner** from **Chart shortlist → Open scanner login** or double-click [Start Chart Scanner.command](scripts/Start%20Chart%20Scanner.command). Complete Kite sign-in in the scanner Terminal and browser. On trading weekdays you can sign in from 06:00 IST until the 15:30 cutoff. The first regular five-minute candle closes at 09:20.
2. **Stop market collection** by pressing **Control+C** in the scanner Terminal. This ends its news checks and clears the current price display. Earlier saved observations remain local. The scanner stops automatically by 15:30 IST and requires another launch to resume.
3. **Stop the dashboard too** by pressing **Control+C** in the Terminal running the dashboard server. Closing a browser tab only closes the view. A launcher that opened an already running dashboard may exit immediately. A separate server can still be active.
4. **Check for scheduled work** in **Quarterly results** before closing the desk. A previously scheduled one-time brief operates independently. To check from the repository folder, run `.venv/bin/python scripts/install_morning_brief.py status`.

**Five-minute scan complete** means one round finished. **[Process completed]** or a returned shell prompt means that Terminal's foreground command exited. You can close a completed window. Run this in another Terminal to list the desk server and research processes on this Mac, including a scanner between rounds.

```sh
pgrep -fl 'backend\.app\.(session_scanner|kite_capture|catalyst_watch|paper_trial|brief_jobs|exchange_brief|main:app|ideas\.worker)( |$)' || echo "No research processes running"
```

Look for `session_scanner` for the scanner and `main:app` for the dashboard. A dashboard alone can display saved results without collecting market data.

### Reading the dashboard

The top bar separates loading the page from analyzing data. Each live section shows the last completed analysis, the age and cutoff of its inputs, and whether another run is in progress. **Activity** shows the other jobs. A new completion time can refer to the same candles. Check the cutoff and coverage before interpreting a result. Opening a tab reads saved results without starting the scanner or a model.

- **[Stock review](http://127.0.0.1:8000/desk#review)** accepts a name or symbol from the dated options roster, including stocks outside both top fives. Compare the move since the prior session with the last 30 minutes, switch between peer mean and median, check news coverage, and test a reversal against a continuation. Reanalyze uses the latest saved scan without calling a model or broker. [How to read it and assessment of the research kit](strategies/STOCK_REVIEW.md)
- **[Live moves & news](http://127.0.0.1:8000/desk#moves)** shows provisional opening quote snapshots from 09:15 IST on an early signed-in watch. After the first five-minute scan, compare **Opening gap**, **Since open**, **First 15 min** and **Last 30 min** as their price windows complete. Rank opening moves by broad sector gap or raw stock move. The rolling view also supports Nifty 50. Expand the news section to see what was known when the scanner first saw the move. **Chart & news** is available on saved observations only. [Timing and limitations](strategies/OPENING_RESEARCH.md)
- **Chart shortlist** shows up to five options-listed NSE stock underlyings approaching the previous regular session's high or low. Open the scanner login once each trading weekday, complete Kite sign-in on the Mac and leave its Terminal running. The scanner collects completed five-minute candles, records actual receipt times and shows per-stock coverage. It can rank once twenty session candles are complete, from 10:55 IST. Open a candidate for its chart, reasons, distances and invalidation.
- **Quarterly results** shows upcoming meetings and published quarterly filings from NSE. Choose **Reanalyze** for an immediate check or **Schedule once** for one future run. Each check covers today through the next weekday, including the entire weekend before Monday. Archive and feed checks, their cutoffs, and any missing coverage are visible in the panel. The brief works independently of Kite and uses no AI.
- **Trade ideas** runs when you select **Reanalyze**. With AI off, the filters run locally. With AI enabled, eligible candidates can use the subscription selected in the top bar. Selecting the model by itself never starts a review.
- **Watch levels & alerts** saves your price levels across restarts. It records in-app alerts for fresh closes near manual levels and qualifying scanner zones. Open the desk to see new alerts or read the recent alert history later.
- **[Paper tests](http://127.0.0.1:8000/desk#strategies/paper)** shows earlier results. Expand **Earnings gaps after a rise or fall** for a [separate historical comparison](strategies/TREND_COMPARISON.md). Compare nine fixed strategies across three times of day, test filters on identical level signals, and check the separate historical sample. The original Nifty and news study follows below. [Rules and findings](strategies/OPENING_RESEARCH.md)
- **[Blind review](http://127.0.0.1:8000/desk#strategies/blind)** compares two ways to order a shortlist. Rate four rounds of fictional charts before the methods are revealed. The first review stays in this browser. [Procedure and limits](strategies/RESEARCH_LOG.md#2026-12-17-1029-ist--blind-chart-review-v1)
- **Strategy research** at `/desk#strategies/overall` compares two methods on the same archived scan times. Open **Support & resistance** for the level approach or **Relative moves** for stocks moving unusually far from their peers. Choose a period, session and cutoff, inspect the reasons and candle history, then reveal the next 30 minutes. The live relative view also shows large differences from Nifty 50 even when the level filter does not qualify them.
- **Historical replay** at `/history` offers 84 historical scan times across two fixed 2025 cohorts. Select a stock, inspect the chart blind, then reveal the following 30 minutes. These studies use a locally stored minute archive with reconstructed availability. The fixture demo remains at `/`. [Historical chart trial](docs/CHART_TRIAL.md)
- **Explain the ranking with ChatGPT**, under the chart rules, uses the host's official Codex CLI signed in with ChatGPT. It sends a fixed educational prompt, keeps the answer for the current server process, and declines API-key mode. Ranking, filings, alerts and replay run locally without model calls. [Codex authentication](https://developers.openai.com/codex/auth/)

### Replay and compare strategies locally

**Strategy research → Overall** starts with two shortlist tests on new dates. Switch **Rule under test** to compare the level and peer-relative screens with the other stocks the desk could have shown at the same time. It reports level revisits and the subsequent stock move separately. The test used 33 sessions across December 2025 and February 2026. [Protocol](docs/SHORTLIST_TEST.md) · [Results and reproduction commands](docs/STATUS.md#shortlist-tests-on-new-dates)

Open **Compare January and March methods** in the same tab to inspect the 32-session test of the level approach, proximity-matched controls, one-hour confirmation and opening-range continuation. It reports directional outcomes, average signed stock moves, assumed round-trip costs and same-time comparisons. [January/March results and data requirements](strategies/HISTORICAL_METHODS.md)

From the project folder run `.venv/bin/python -m backend.app.strategy_store` to build the historical comparison in `private-data/strategies/experiments.sqlite3`. The inputs are the two local private 2025 chart archives. Repeating the command reuses matching versions. The SQLite file preserves observations across days and keeps rule versions, data fingerprints, actual build times and outcome records. The live session viewer keeps its prices separate from these archives. Browsing and rebuilding the archive use zero broker or model requests.

The relative-move trial compares a stock’s 30-minute return with an equal-weight average of at least three other eligible, price-checked shares in the same historical cohort. The independent outlier list uses a fixed one-percentage-point absolute gap. The scored setup additionally requires an approach to yesterday’s high from inside the range on relative strength, or to its low on relative weakness. Live moves first ranks the absolute gap against the equal-weight mean of at least three other measured stocks in the same [Nifty 500 broad sector](https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv). An unavailable peer result is blank. The separate Nifty comparison uses at most one shared index candle request per round. Switching lists reads the same scan. The sector ranking is for observation and leaves the original paper methods intact. The scored live screen uses the other eligible stocks in the scan as peers. An observed quarterly filing can be displayed alongside a live outlier. The cause of the move remains unknown.

Selected stock charts show the most recent complete 15-minute, 30-minute, one-hour and four-hour session-aligned candles and the preceding completed calendar week and month. Missing bars, incomplete calendar coverage or a known ex-date within a longer period prevent a multi-session reading. Higher-timeframe readings are descriptive and do not change either ranking. Full historical and sector-index context requires dated source coverage. [Research protocol and observed results](docs/CHART_TRIAL.md#comparing-methods-at-five-minute-intervals)

### Reanalyze a section

The session viewer updates prices automatically. The following controls apply only to saved data. **Price analysis** recomputes the chart shortlist, both large-move lists and eligible watch levels from the latest saved candles. New prices still require the signed-in scanner. A 30-minute comparison advances with completed five-minute captures. **News & filings** checks the public feeds and reviews the saved moves. During a scanner session it also checks for due feeds in the background. A later news review stays separate from evidence known when prices were captured. **Paper tests** scores available outcomes from saved data. Frozen research and pinned price captures remain read-only.

### Schedule one quarterly brief

Scheduling defaults to off. In [Quarterly results](http://127.0.0.1:8000/desk#earnings), choose **Schedule once**, select a future date and time before 15:30 IST, optionally include **News & filings**, then choose **Save schedule**. Edit or cancel it there. The suggested 06:00 time has no effect until saved. A standalone **Reanalyze** leaves a future schedule unchanged.

Keep this Mac on India Standard Time, awake, signed in and online for an on-time run. The dashboard can be closed. A delayed wake or login can still run the job that same day before 15:30 IST. The schedule is consumed before collection, including when source coverage is incomplete. A missed day is never replayed on a later date. Earlier installations with a recurring launch agent should remove it using the uninstall command below.

```sh
.venv/bin/python scripts/install_morning_brief.py status
.venv/bin/python scripts/install_morning_brief.py uninstall
```

The optional CLI equivalents are `run-now` or `install --at YYYY-MM-DDTHH:MM+05:30` with an optional `--include-news`. Private snapshots stay on the host. [Zerodha setup, cost and limits](docs/ZERODHA_SETUP.md)

## Run on your computer

Requirements: Python 3.11+ and Node.js 22.22.2+, 24.15+ or 26+ (the locked test dependencies require these versions). With nvm, run `nvm install` and `nvm use` from the repository root. Run the backend commands from the repository root.

Terminal 1:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2:

```bash
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite (normally http://127.0.0.1:5173). Append `/desk` for daily research or `/history` for historical replay. The frontend forwards `/api` requests to port 8000. Keep both processes running. Historical replay needs the local trial archives described below. The synthetic demo runs from the bundled fixtures.

For the backend's recorded dependency versions, install `backend/requirements.lock` before the editable project:

```bash
.venv/bin/python -m pip install -r backend/requirements.lock
.venv/bin/python -m pip install --no-deps -e .
```

## Verify behavior

```bash
.venv/bin/python -m unittest discover -s backend/tests -v
.venv/bin/python -m backend.app.validate
npm --prefix frontend test
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

With the development servers stopped, run the HTTP integration check:

```bash
.venv/bin/python scripts/check_http.py
```

It starts and stops its own servers on loopback ports 8000 and 15173 and verifies all three replay times through the real frontend proxy. It is not a visual browser check.

For rendered browser verification, install Google Chrome and stop the development servers, then run:

```bash
npm --prefix frontend run test:browser
```

Playwright uses installed Chrome and starts its own servers on ports 8000 and 15173. Eight checks cover desktop, tablet, mobile and narrow-mobile layouts, all replay times, evidence cutoffs, exclusion reasons, keyboard navigation, automated accessibility checks, and an actual backend shutdown/restart. Screenshots and failure traces stay in ignored `artifacts/browser/`. The suite stops only its own backend process and refuses an occupied backend port. This is Chromium verification, not a Safari/Firefox or physical-device certification.

In the dashboard, change the replay clock:

1. **09:30 IST:** the opening range has just completed; a later confirmation bar is still needed.
2. **09:35 IST:** the clean fictional example qualifies for the underlying screen. Other examples show waiting or exclusion reasons.
3. **09:40 IST:** a later synthetic evidence item becomes available. It must not appear at 09:35.

Select the unknown-fundamentals example: missing financial evidence stays unknown. Select excluded examples to see eligibility and stale/missing-data reasons. A qualified underlying still says its option contract has not been evaluated. Stop the backend and refresh: the UI should show an error, never replacement prices.

## What the screen computes

`opening-range-v0.1` compares the latest completed close with the high of exactly the first three five-minute session bars. It also compares stock and benchmark returns from their respective first session opens at the same bar end. Every required record must be available by the replay clock. Missing/stale data and unknown or ineligible listed-options status block qualification.

Priority is a deterministic research ordering, **not a probability of profit**. Fundamentals are a separate sourced-evidence panel in this milestone, not a bullish vote. No buy/sell action is provided.

## Bring data later

The [quarterly-results calendar pilot](data/README.md#quarterly-results-calendar) can already replay scheduled meetings, revisions and published results from local CSVs. It runs independently of the dashboard and uses Python's standard library.

The CLI can validate a directory containing the four CSV files described in [data/README.md](data/README.md):

```bash
.venv/bin/python -m backend.app.validate /absolute/path/to/your/csv-directory
```

External directories are labelled `unverified_import`. Schema checks establish structural validity. The demo serves the bundled synthetic fixtures. Historical replay uses the two fixed local cohorts in `private-data/chart-pilot` and `private-data/chart-november`; its coverage panel shows which stocks passed the historical checks.

Keep credentials, trade exports and proprietary datasets in ignored local storage, not this public code repository. Kite credentials are entered in the Terminal on the host and last for the collector process.

## Project map

- `frontend/`: React dashboard, typed API client and CSS modules.
- `backend/app/`: CSV validation, point-in-time chart rules, local collectors, watch levels and HTTP routes.
- `backend/tests/`: meaningful data and time-boundary regression tests.
- `data/synthetic/`: explicitly fictional input fixtures.
- `docs/PROJECT_BRIEF.md`: agreed scope and unresolved product choices.
- `docs/MILESTONE_1.md`: synthetic replay behavior and its acceptance criteria.
- `docs/API_CONTRACT.md`: shared response contract.
- `docs/STATUS.md`: verified progress and next work.
- `docs/LOCAL_CODEX_HANDOFF.md`: instructions for continuing in VS Code.

## Development and deployment

The repository holds the research rules, interfaces and test protocols. Read `AGENTS.md` before changes. Run this personal dashboard on loopback. Private SQLite stores and the macOS morning schedule live on the owner's machine. Exchange holidays and special sessions need separate treatment before expanding the schedule.

The next empirical step is an authenticated market-hours scan across the full universe to measure coverage, cycle duration and alert frequency. A contract-level return study would also need timestamped executable quotes, costs and a realistic delay for a manual trade.
