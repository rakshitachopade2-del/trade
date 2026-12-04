# AI trade ideas, data freshness and reliability: build plan

Written 4 December 2026 (IST) from an audit of the repository and the private data saved through 3 December. Read `AGENTS.md`, `docs/PROJECT_BRIEF.md` and `docs/STATUS.md` first. This plan adds to those documents and doesn't replace them.

## Goals

1. **Reliability first.** Each existing tab must show truthfully whether it is working, and the failures found in the audit must be fixed.
2. **One freshness standard on every tab.** Every tab shows when its market data ends, when the analysis ran, when the next update is due, and whether the result is stale.
3. **A new, isolated "AI trade ideas" tab.** It recommends long, short or no trade on the underlying stock, with reasons, an entry, a stop, a target and the expected size and timing of the move. The trader picks any option contract and places every order manually.
4. **Smart re-analysis.** Store evidence and verdicts locally, and re-run the AI only when something relevant has changed.
5. **A scorecard.** Every idea is logged before its entry and graded afterwards, so the AI earns trust with evidence rather than claims.

The scope adds the stock-direction recommendations the user asked for on 4 December. The rest of `AGENTS.md` still applies. There is no order placement, no broker credentials in the frontend, deterministic calculations live in code, and only information available at the as-of time may be used. Nothing claims a probability of profit unless the scorecard measured it.

## 1. Audit findings (3 December data)

Commands used: `python -m unittest discover -s backend/tests` (250 passed), `npx vitest run` (54 passed), plus a local server on the saved `private-data` with every `GET` endpoint probed (all HTTP 200). The tests pass. The problems are in live behaviour and in how the UI reports it.

| Tab | Works? | What the data shows | What the user sees |
|---|---|---|---|
| Chart shortlist | **Unreliable live** | 30 Nov 11:05–15:15: 217/217 stocks screened every 5 min, 18–35 qualified. **1 Dec: no scan between 12:05 and 13:05. Every scan from 13:05 to close screened 0 of 218 stocks** (per scan: `cycle_deadline` 185–218 stocks, `price_request_failed` up to 33). Lag from candle end to scan rose to 15–22 min (normal is 1.5–3 min). 1 Dec 10:50–11:20 also failed. No scans on 2 or 3 Dec. | An empty list labelled "Partial". That looks like "no setups today" when the scanner had actually failed. |
| Live moves & news | Depends on the scanner | Last source check 1 Dec 15:10. Outliers are empty whenever the scan is empty. | Empty, with no reason given that the upstream scan failed. |
| Quarterly results | Runs, but always looks broken | 14 runs from 30 Nov to 3 Dec: 13 "partial" and 1 "unavailable". **Every run is partial because NSE posted no daily report for 10 and 24 Nov.** Those are probably exchange holidays, which `exchange_brief.py` doesn't model (see its own comment by `"one or more weekday report files absent"`). On 30 Nov and 1 Dec, one unmatched RSS entry also marked a whole feed as `error`. 3 Dec 06:04: every source failed with a DNS error (the Mac was offline after waking) and there was **no retry**. Zero events every day, which is expected: these are quiet weeks, and Q3 (Oct–Dec) results typically arrive from mid-January to mid-February. | A permanently yellow "partial" badge on an empty list. It reads as a dummy tab. |
| Watch levels & alerts | Works | Manual levels and alert history load. Scanner alerts stop when the scanner fails. | No sign that scanner alerts are paused. |
| Strategy research (Overall, levels, relative) | Works (historical) | Built from frozen archives. It doesn't change during the day. | The activity bar shows the live chart-scan status here, which is irrelevant to a historical view. |
| Paper tests | Works, with gaps | Forward cohort through 1 Dec: 104 signals, 66 scored, **28 missing** (probably the 1 Dec afternoon gap; to be confirmed against the ledger). After a 0.05% cost every rule is negative except `opposite_level` (+0.01%). The level-bounce direction averaged −0.06% gross over 30 trades. | Counts without saying why 28 are missing. |
| Historical replay (`/history`) | Works | Fixed archives. | Fine. |
| "Explain with ChatGPT" button | Works, but limited | It sends one fixed educational prompt. No live data reaches the model, and the answer is cached once per server run. | It looks like AI analysis but is a static explanation. |

The current status UI has some good parts to reuse: `ActivityBar.tsx`, `collectorActivity.ts`, `workspace_activity.py` with its locked worker markers, and `useLocalRequest.ts` polling every 30 s. Its gaps:

- It shows only one job, chosen by the URL hash, and never explains a "partial" state.
- It has no "next update due" for the chart scan, and no age ("data is 14 min old").
- It doesn't distinguish "market closed", "scanner not started", "scanner failed" and "running normally".

## 2. Phase 1: reliability fixes (do these before building anything new)

1. **Chart scanner afternoon failure.** Reproduce from `private-data/kite/cash-candles.sqlite` (`workspace_scans` for 1 Dec) and the collector code (`kite_capture.py`, `universe_capture.py`, `kite_capture_data.py`).
   - Find why cycles overran and price requests failed: Kite 429/rate limit, token expiry, network, or another process sharing the API key.
   - Fix it so that a slow cycle **drops to the latest bar and catches up** instead of falling further behind.
   - Retry failed symbols within the cycle. Record an explicit `failed` state when fewer than 80% of stocks were screened.
2. **Never present a failed scan as an empty shortlist.** If `screened` is below 80% of the universe, the tab says "Scan failed: N of 218 stocks priced at HH:MM. Shortlist unavailable", and scanner alerts show as paused.
3. **Quarterly brief status.**
   - Load the NSE trading-holiday list (published yearly), so that a missing report on a holiday isn't counted as a gap. Store it with its source and date. The freshness rules and the scanner need the same calendar.
   - Only a source that can't be read, or a read error, makes the brief partial. An individual unmatched RSS entry becomes a counted note.
   - If the 06:00 run hits network errors, retry at 06:10, 06:30 and 07:00, keeping the actual run times.
   - When there are no events, show "No results meetings for listed-option stocks between X and Y". Add "Results season: Q3 results expected mid-Jan to mid-Feb" when that applies, worked out from the NSE event calendar's next meeting dates, not hard-coded.
4. **Paper tests.** Show the missing-observation reasons, for example "28 missing: scanner had no prices for 1 Dec 13:05–15:30".

Each fix gets a regression test built from the 1 Dec and 3 Dec records.

## 3. Phase 2: one freshness standard for every tab

### Which time to show

Show the **market-data cutoff** as the headline, because that is what any result is "based on". Show the analysis start and finish underneath.

> **Based on data up to 10:00** · analysed 10:01–10:03 · next update ≈ 10:07 · 3 min old

If a new analysis is running: **"Updating… (started 10:06). Showing results based on 10:00."** The old results stay visible with a muted "updating" marker. They are never blanked.

### Backend: one `freshness` block on every live endpoint

Add the same object to `/api/workspace/charts`, `/relative-moves`, `/earnings`, `/alerts`, `/api/research/paper-tests` and the new ideas endpoint. Compute it in one helper, `backend/app/freshness.py`, from data already stored.

```json
"freshness": {
  "state": "fresh | updating | stale | failed | market_closed | not_started",
  "data_cutoff": "2026-12-04T10:00:00+05:30",
  "analysis_started": "...", "analysis_finished": "...",
  "next_expected": "2026-12-04T10:07:00+05:30",
  "coverage": {"done": 218, "total": 218},
  "reason": "Plain-English sentence when state is not fresh"
}
```

Rules, all in IST, using the exchange session calendar that already exists:

| Tab | Normal cadence | `stale` when | `failed` when |
|---|---|---|---|
| Chart shortlist, Live moves | 5 min | now > data_cutoff + 12 min during market hours | coverage < 80% or worker marker in `error` |
| AI trade ideas | Event-driven, at least every 15 min | now > data_cutoff + 20 min during market hours | the latest run errored, or an AI call failed for every candidate |
| Quarterly results | Daily 06:00 | the last success is before today's 06:00 run (after 07:30) | every source failed |
| Paper tests | 20 s while the market is open | as the chart shortlist | the worker is in `error` |
| Alerts | Follows the scanner | scanner stale | scanner failed ("scanner alerts paused") |

Use `market_closed` outside 09:15–15:30 and on holidays: "Market closed. Last data 15:25 on Tue 1 Dec." Use `not_started` when today has no collector marker: "Scanner not started today. Open scanner login." Historical tabs carry no live freshness. Show "Historical study · frozen dataset" instead, and let the activity bar skip live job status on those tabs.

### Frontend

- Add one `Freshness` component, with its own CSS module, rendered at the top of every live tab from the `freshness` block.
- **Updating** shows a spinner and "started HH:MM". **Stale** is amber, with the age. **Failed** is red, with the reason and a fix hint. **Closed** and **not started** are grey.
- A ticking "x min old" label recalculates every 30 s on the client.
- `ActivityBar` keeps the overview but maps each tab to its own job, and the AI ideas tab gets its own job (`ideas`).
- Add tests for each state, including the "previous data stays visible while updating" behaviour and a fake clock crossing the stale threshold.

## 4. Phase 3: the AI trade ideas tab

### Isolation

All new code lives in separate files. It reads other modules' stores and never writes to them.

- Backend: `backend/app/ideas/` (package) with `evidence.py`, `fingerprint.py`, `agent.py`, `tools.py`, `ledger.py`, `routes.py`, `worker.py`, plus `backend/tests/test_ideas_*.py`.
- Frontend: `frontend/src/components/TradeIdeas.tsx`, `TradeIdeas.module.css`, `frontend/src/ideasData.ts` and their tests. The only edits to existing files are one `panels` entry in `ResearchDesk.tsx`, router registration in `main.py`, and the activity job.
- Storage: `private-data/ideas/ideas.sqlite3`, which is git-ignored like the other stores.

### Pipeline

1. **Candidates (code only, no AI).** These come from the desk's existing outputs:
   - Nifty-relative outliers with no or routine news (setup A)
   - stocks that moved on a quarterly-results filing in the last 10 sessions (setup B)
   - stocks on the level shortlist whose daily trend agrees with the level direction (setup C)

   Typically that is 0–15 candidates a day, not 218.
2. **Evidence pack (code only).** For each candidate, build one JSON document from existing stores, adding daily candles once per day:
   - **Trend:** daily trend (20/50-day EMA slope and position), weekly position.
   - **Levels:** previous day, previous week, 20-day swing high and low, and today's opening range.
   - **Indicators:** 5-min RSI(14) and Bollinger(20, 2) (reuse `chart_patterns.py`), daily ATR(14).
   - **Today's move:** move in ATR units and against Nifty and sector peers, plus volume against the 20-day average at the same time of day.
   - **Results:** the latest quarterly filing, its date and the reaction move.
   - **News:** the news classification and its sources.
   - **Upcoming events:** results meeting within 5 sessions, ex-date, and whether the stock is in the NSE F&O ban list (no new option positions are allowed then).
   - **Market:** Nifty's day so far.
   - **Inputs:** every field carries its source and timestamp.
3. **Agent (AI).** One run per candidate, reading the evidence pack. It may call read-only tools to dig further, at most 8 calls and 3 minutes per candidate:
   - `filing_text(symbol, id)`
   - `peers(symbol)`: same-sector stocks' moves today
   - `daily_history(symbol, days)`
   - `past_similar_moves(symbol)`: this stock's own history of comparable moves and what followed
   - `nifty_context()`
   - `idea_history(symbol)`: previous verdicts and outcomes

   It has no network access beyond these tools, and no order tools.
4. **Validated output.** The JSON matches the schema below. Invalid output is retried once, then stored as `analysis_failed`.
5. **Ledger.** Every actionable idea is written before its entry window, with the data cutoff.

### Engine

Follow the pattern in `workspace_tools.py`: a local CLI under the user's subscription, with no API key and no paid inference.

- Run Claude Code headless: `claude -p` with JSON output, a restricted tool allowlist and a turn limit. Check `claude --help` for the current flags.
- Keep the engine behind one function so Codex (ChatGPT) can be swapped in.
- Send the model **derived evidence** (indicators, levels, summaries and short filing excerpts), not raw Kite candle dumps.
- Background AI runs need an explicit on/off setting in the tab, off by default, per the project brief's consent rule.

### Output schema (one per candidate)

```json
{
  "symbol": "PIIND", "data_cutoff": "...", "setup": "A_no_news_fade | B_results_drift | C_trend_pullback",
  "verdict": "long | short | no_trade",
  "entry": {"type": "limit|on_confirmation", "zone": [3812.0, 3820.0], "trigger": "plain-English condition"},
  "stop": 3868.0, "targets": [3760.0, 3725.0], "reward_risk": 2.1,
  "expected_move_pct": [1.2, 2.0], "expected_time": "1-3 sessions", "time_stop": "close of day 3",
  "confidence": "low | medium | high",
  "reasons_for": ["..."], "reasons_against": ["..."], "invalidated_if": "...",
  "checks_run": ["filing_text", "peers"], "evidence_refs": ["source ids"]
}
```

`no_trade` is the default and must state its reason. Ideas with a reward-to-risk below 2 are converted to `no_trade` in code.

## 5. The trading playbook given to the agent

Put this text in `backend/app/ideas/playbook.md` and version it (`playbook-v1`). The agent may adapt which checks it runs (that is the "flexible" part), but not the hard rules.

### Setup A: fade an extreme move that has no news

Research basis: Chan (2003, *Journal of Financial Economics*) found reversal after extreme moves without public news, and drift after moves with news. That evidence uses monthly horizons. The desk's 30-minute paper test was flat, so this tests 1–5 day holds.

- **Qualifies:**
  - the stock has moved ≥ 2× its daily ATR, and ≥ 2 points against both Nifty and its sector peers
  - the news check is `no_match` or routine with at least partial coverage
  - the move isn't sector-wide (fewer than half of the sector's peers moved the same way by ≥ 1 ATR)
- **Entry:** wait for exhaustion, not the first spike. After at least 30 minutes, look for no new extreme over 3–6 five-minute bars and a close back inside the prior bar's range. Prefer entries after 10:30.
- **Stop:** beyond the day's extreme plus 0.25 ATR.
- **Targets:** 50% retracement of the move, then the prior close or VWAP.
- **Time stop:** 3 sessions.
- **Skip:**
  - a filing, results meeting or ex-date within 5 sessions
  - a Nifty trend day (index moved ≥ 1% one way and still at the day's extreme)
  - the agent's filing or peer check finds an explanation

### Setup B: drift after quarterly results

Basis: post-earnings drift. Indian studies report drift after bad earnings news lasting over a week.

- **Qualifies:**
  - a results filing within the last 10 sessions, with a reaction ≥ 1.5 ATR on the first full session
  - the direction agrees with the reported change (year-on-year profit and revenue, same basis). Without consensus estimates, label the surprise as "proxy".
- **Entry:** on a pullback that holds the reaction day's midpoint (long) or stays below it (short).
- **Stop:** beyond the reaction day's opposite extreme.
- **Time stop:** 10 sessions.
- **Bias:** negative surprises carry more weight.

### Setup C: pullback to a level in the direction of the trend

This is a hypothesis to be tested by the scorecard, not established evidence.

- **Qualifies:**
  - the daily close is above the rising 20 and 50 EMAs (long), or below falling ones (short)
  - the desk's level shortlist shows an approach to support (long) or resistance (short)
  - 5-min RSI ≤ 35 and turning (long) or ≥ 65 and turning (short)
  - Nifty isn't moving more than 0.7% against the trade
- **Stop:** beyond the level plus 0.25 ATR.
- **Target:** the prior swing, with reward-to-risk ≥ 2.
- **Time stop:** 2 sessions.

### Hard rules (enforced in code after the AI answers)

- Reward-to-risk is at least 2 to the first target. Every idea has a stop and a time stop.
- No new ideas before 09:45 or after 14:45. No idea on a stock with results due within 2 sessions, or in the F&O ban list.
- Show at most 5 actionable ideas a day. If more qualify, rank by confidence, then reward-to-risk.
- Confidence:
  - **high:** all setup criteria are met, there are ≥ 2 independent confirmations (volume, peer divergence, a clean level, multi-timeframe agreement) and no red flags
  - **medium:** criteria are met but there's one concern
  - **low:** criteria are met but there are several concerns. Show these as "watch only".
- The tab shows each idea's expected move and timing, because the trader uses options. An option buyer needs a move that is big enough and fast enough, so choose an expiry with time to spare (roughly 2× the expected holding time). Avoid buying options straight after a spike, when implied volatility is inflated. The trader still makes the contract choice.
- Position size is the trader's decision. The tab may show "risk per trade ≤ 1% of capital" as a reminder only. No account values are stored.

## 6. Smart re-analysis (cache)

**Daily static inputs** are computed once per stock per day after 09:20 and stored with their date: daily candles and ATR, EMAs, swing levels, previous day and week levels, latest filing and ban list. There are no repeat Kite requests for them.

**Fingerprint.** Each candidate's evidence gets a fingerprint, `sha256` over:

- the setup type, session date and playbook version
- the IDs of the latest filing and news items
- the active level and its side
- the price bucket: the last price rounded to 0.5 ATR
- whether price is inside the entry zone, past the stop or past a target

**When to re-run the AI** (only one of these needs to apply):

- the fingerprint changed
- the previous verdict is older than 60 minutes and price is within 0.5 ATR of its entry zone
- the trader presses "Re-check" on that stock

**Otherwise reuse.** The stored verdict is shown with "Analysed 10:03 · inputs unchanged". A `no_trade` verdict with an unchanged fingerprint is never re-run that day. The next session starts fresh, but `idea_history` gives the agent its past verdicts and outcomes as memory.

**SQLite tables** in `private-data/ideas/ideas.sqlite3`:

| Table | Purpose |
|---|---|
| `static_daily` | symbol, date and the computed daily features, as JSON |
| `evidence` | symbol, data_cutoff, fingerprint, the evidence JSON and source IDs |
| `analyses` | id, symbol, fingerprint, engine, prompt and playbook version, started_at, finished_at, data_cutoff, status, output JSON, tool calls |
| `ideas` | immutable ledger: one row per actionable idea, written before its entry window |
| `outcomes` | idea_id, fill (yes/no), exit reason (target, stop, time), exit price and time, R multiple, net % after 0.05% and 0.10% costs |
| `runs` | each worker cycle: start, finish, candidates, AI calls made, calls skipped by cache, errors (feeds `freshness`) |

Use the WAL journal mode and the atomic patterns already in `workspace_activity.py` and `strategy_store.py`.

## 7. Scorecard

- **Grading.**
  - An idea counts as filled if price trades in its entry zone (or its trigger fires) before the time stop.
  - The exit is whichever comes first: stop, first target, or time stop at that session's close. If a bar touches both the stop and the target, count it as a stop.
  - Record the R multiple and the net % after costs.
- **Comparisons**, all on the same candidates:
  - (a) the setup's rule direction with no AI judgement
  - (b) the opposite direction
  - (c) no trade
- **The tab header shows:**
  - ideas, fill rate, win rate, average R, expectancy (in R and net %), and the AI against the rule-only baseline
  - a warning while fewer than 30 ideas are graded: "Too few graded ideas to judge"
- **Reveal outcomes later.** Outcome reveal stays hidden while an idea is live, the same principle as the historical replay.

## 8. UI for the tab

- **Header.** Freshness block, AI on/off switch, engine name, scorecard strip, and "Today: N candidates · M analysed · K reused from cache · J ideas".
- **Idea cards, actionable first.** Each card shows:
  - symbol, a Long or Short badge, setup name and confidence
  - entry zone or trigger, stop, targets, reward-to-risk
  - expected move and timing
  - three reasons for and two against
  - a "Checks the AI ran" disclosure, source links, and a link to the chart in Chart shortlist
- **"Watch / no trade" list, collapsed.** One-line reasons.
- **Ledger view.** Past ideas with their outcomes.
- **States.** Empty states are explicit: "No candidates passed the filters since 09:45", "AI off", "Scanner failed".
- **Standards.** Accessible: keyboard navigation and readable contrast. Works at 320, 390 and 1440 px.

## 9. Order of work and acceptance

1. Phase 1 reliability fixes, with regression tests from the 1 and 3 Dec records.
2. Phase 2 freshness block and component, on all live tabs.
3. Ideas backend in this order: evidence (pure functions with tests), fingerprint and cache, ledger and grading, then the agent runner with a fake engine in tests, then routes and the worker.
4. Ideas tab frontend and tests.
5. A live market-hours trial on the Mac. Record in `docs/STATUS.md` what ran, the AI calls made against those skipped, any failures and the first ideas.

**Done** means:

- all existing and new tests pass
- `npm run build` passes
- a full market session runs without a silent failure
- every live tab shows a correct freshness state through open, intraday, failure and close
- the cache skips at least 70% of possible AI calls after 11:00 on a normal day
- every idea in the ledger has a pre-entry timestamp

## 10. Prompts for Claude Code sessions

Run Claude Code in the repository on the Mac, where the Kite login, the private data and the 06:00 schedule live. Use one session per phase. Start each with:

> Read `CLAUDE.md`, `AGENTS.md`, `docs/STATUS.md` and `docs/AI_TRADE_IDEAS_PLAN.md`. We are doing Phase N of the plan. Inspect `git status` first. Work in small commits. Record actual commands and results in `docs/STATUS.md`. Never claim an unrun check passed.

- **Phase 1:** "Do section 2 of the plan. Start by reproducing the 1 Dec chart-scanner failure from `private-data/kite/cash-candles.sqlite` and the collector code. Explain the root cause to me before changing code. Then make the fixes and regression tests for sections 2.1–2.4."
- **Phase 2:** "Do section 3. Add `backend/app/freshness.py` and the `freshness` block to every live endpoint, then the shared `Freshness` component on every live tab, with tests for each state using a fake clock. Keep old data visible while updating."
- **Phase 3a:** "Do sections 4 and 6 for the backend only, up to and including the ledger and grading in section 7. Use a fake engine in tests. No AI calls yet."
- **Phase 3b:** "Add the Claude Code headless engine from section 4 behind one function, with the tool allowlist, turn limit, schema validation and consent switch. Show me one real run on a saved candidate before enabling the worker."
- **Phase 4:** "Build the AI trade ideas tab in section 8 with its tests, then run the browser checks at 320, 390 and 1440 px."
- **Phase 5:** "During market hours, run the full desk with the ideas worker and fix anything that fails. Then update `docs/STATUS.md` with the session record and the section 9 acceptance checks."
