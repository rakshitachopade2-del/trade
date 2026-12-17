# Milestone 1 API contract

API prefix `/api`. Development UI forwards `/api` to `http://127.0.0.1:8000`. No CORS wildcard, remote exposure or authentication required for this loopback-only prototype.

`GET /api/health` returns `{ "status": "ok", "mode": "synthetic_demo", "orders_enabled": false }`.

`GET /api/demo` returns:
```json
{
  "mode": "synthetic_demo",
  "label": "Synthetic demo data — not current market data",
  "source": "Bundled synthetic fixtures",
  "replay_times": ["2026-10-30T09:30:00+05:30", "2026-10-30T09:35:00+05:30", "2026-10-30T09:40:00+05:30"],
  "default_as_of": "2026-10-30T09:35:00+05:30"
}
```

`GET /api/replay?as_of=<URL encoded ISO8601 with offset>` returns this shape. All optional values are JSON null, not NaN. `rank` ranks only qualified screens, sorted by relative return descending with symbol as tie breaker. Other cards have null rank. ALL five fixture underlyings have cards, including exclusions.
```json
{
  "mode": "synthetic_demo",
  "as_of": "2026-10-30T09:35:00+05:30",
  "rule_version": "opening-range-v0.1",
  "source": "Bundled synthetic fixtures",
  "summary": {"total": 5, "qualified": 1, "watching": 1, "blocked": 3},
  "candidates": [{
    "symbol": "DEMO_ALPHA", "name": "Alpha Industries (fictional)", "sector": "Industrials",
    "rank": 1, "state": "qualified", "reason_codes": ["BREAKOUT_CONFIRMED"],
    "reasons": ["A completed close is above the first 15-minute range and relative return is positive."],
    "last_price": 103.0, "last_bar_end": "2026-10-30T09:35:00+05:30",
    "opening_range_high": 102.0, "opening_range_low": 99.0,
    "return_pct": 3.0, "benchmark_return_pct": 0.3, "relative_return_pct": 2.7,
    "eligibility": "eligible", "fundamentals_status": "available",
    "evidence": [{"id": "alpha-results-v1", "kind": "quarterly_result", "title": "Synthetic quarterly result",
      "summary": "Illustrative revenue growth, not a real company filing.", "period": "DEMO quarter",
      "source": "Synthetic fixture", "source_url": null,
      "published_at": "2026-10-30T08:30:00+05:30", "available_at": "2026-10-30T08:31:00+05:30"}],
    "bars": [{"bar_end":"2026-10-30T09:20:00+05:30","close":100.0}],
    "contract_status": "not_evaluated"
  }]
}
```

Allowed `state`: `qualified`, `watching`, `blocked`. Allowed `eligibility`: `eligible`, `ineligible`, `unknown`. `fundamentals_status`: `available`, `unknown`. API rejects naive/malformed timestamps with HTTP 422. Report invalid local datasets on startup with file/row errors. No HTTP upload route in this milestone. Backend CSV loader can read a custom directory through an explicit CLI validation command; default HTTP server always serves bundled synthetic fixtures to avoid mislabelling imported real data.

The prototype returns screens, not trade instructions. All contract statuses stay `not_evaluated`. No buy/sell buttons, option prices, lot sizes or returns are manufactured.

## Local historical chart replay

The `/history` page uses a separate read-only API. Supported cohorts are `october` and `november`, corresponding to the two private 2025 trial directories. Each response identifies its cohort, rule version, archive revision, price source and timing assumption. These routes read local files and make no calls to Kite.

| Route | Data returned |
| --- | --- |
| `GET /api/history/{cohort}` | Evaluation dates, symbols, pre-period price check and selectable scan times |
| `GET /api/history/{cohort}/scan?as_of=...` | Frozen ranks, levels, indicator values, coverage and current-session candles for the ranked charts. Every returned bar ended by the price cutoff and was available by the scan time. The trial assumes one minute after close for archived bars without receipt times. |
| `GET /api/history/{cohort}/reveal?as_of=...&symbol=...` | Later candles for a selected ranked stock, the exact scoring window, whether the selected level was revisited, and aggregate results for the period. The first five-minute bar after the price cutoff is set aside for manual review. The following six bars are scored. A missing scoring bar produces an unknown outcome. |

The API returns HTTP 503 if the required private inputs are missing or invalid, 404 for unknown cohorts, scan stops or unranked reveal symbols, and 422 for malformed timestamps. The synthetic demo can run independently when the archive is absent.

## Private daily workspace

**Foreground session mode, 17 December 2026.** The default Mac scanner sends a bounded JSON snapshot through an owner-only local Unix socket. Only the scanner holds the Kite credentials. No shell command or browser parameter is accepted by this socket. Workspace HTTP responses carry `Cache-Control: no-store`.

- Unpinned `charts` and `relative-moves` return `session_only: true` while this viewer is running. The chart job in `activity.jobs.charts` carries the same flag. A missing flag means the older saved-data interface. While waiting for the first round, the session response has no saved prices. A fresh provisional opening preview can appear in the relative view. First 15 min keeps the actual first observation time, including late starts. The current scanner produces no new pinned price records. Explicit `as_of` queries still read archived records only.
- The viewer does not start paper scoring or evaluate saved alerts. Manual `charts`, `paper` and `ideas` reanalysis return 409 during a session. Public news and quarterly brief requests remain independent. Earlier paper and idea job timestamps can refer to older records. Their idle status appears as paused in the session UI. Once the viewer stops, unpinned requests can show the last saved session, with its original dates.
- `GET /api/workspace/earnings-context` reads and verifies the independent historical earnings study on demand. Returns the source, study ID, archive and review times, two rule versions, the 20-session lookback, 0.25% threshold, filing counts, exclusions and groups. Group keys are `prior` (up, down, flat) and `gap` (up, down, small). Outcomes count extensions, partial and full retracements, little change and small gaps. No single-stock quotes are returned. Missing or inconsistent inputs produce 503.
- `GET /api/ideas/ledger` includes a nullable `grading_version` on each idea. Current scorecards use only `ideas-grading-v2`. Costs apply only to a simulated fill. Comparisons require completed, available five-minute bars to the scheduled close for each counted trading session. Unknown calendars or missing bars leave the comparison pending. Existing v1 rows remain separate.

| Method and path | Behavior |
| --- | --- |
| `GET /api/workspace/activity` | Read the local chart scan, quarterly brief, news, paper-test and trade ideas worker status. Returns an IST `as_of` and `jobs` keyed by `charts`, `earnings`, `news`, `paper` and `ideas`. Reading status makes no exchange, broker or model requests. |
| `GET /api/workspace/charts` | Latest locally observed full scan, reporting session, cutoff, as-of, coverage, corporate-action status, rule version and the first five qualifying equities. An unstarted collector returns a waiting state. |
| `GET /api/workspace/stock-review` | Read the selected session's eligible roster as `data: [{symbol, name}]`. Names fall back to the symbol when a dated issuer master is unavailable. An empty session returns an empty list. An unpinned empty session can include `previousCapture` for explicit replay. |
| `GET /api/workspace/stock-review/{symbol}` | Read a single underlying from the same universe, regardless of rank. Returns the report below. An unknown or ineligible symbol or a missing session gives 404. |
| `GET /api/workspace/brief-schedule` | Returns `state` (off, scheduled, missed or unavailable), nullable `scheduled_at`, boolean `include_news` and `message`. No recurring schedule is implied. |
| `PUT /api/workspace/brief-schedule` | Replace this Mac's one-time alarm with JSON `{"scheduled_at":"2026-12-15T06:00:00+05:30","include_news":true}` using a future minute before 15:30 IST. News defaults to false. The scheduled worker consumes the matching request once before doing work. |
| `DELETE /api/workspace/brief-schedule` | Cancel the pending alarm. Both writes return the schedule representation. A running scheduled check can return 409. |
| `POST /api/workspace/reanalyze/{job}` | Explicitly run one of `charts`, `news`, `earnings`, `paper` or `ideas`. Only ideas accepts an optional `{"use_ai":true}` to request the selected, enabled subscription. Other actions send `{}`. |
| `GET /api/workspace/earnings` | Dated quarterly-results brief, filing window, membership, source status, availability and links. Coverage and stale states remain visible when a source fails. |
| `GET /api/research/earnings-reactions` | Read the latest saved revision of the fixed quarterly reaction study. Returns `{status, report}`. A fresh installation returns `not_run` and a null report. A ready report includes the cutoff, benchmark, rule and input fingerprints, per-company distributions and all event outcomes with release evidence, verified facts, measurement dates and exclusion reasons. Database read errors yield 503. Loading this route performs zero exchange, broker or model requests. |
| `GET /api/workspace/alerts` | Saved manual stock levels and the latest 100 scanner/manual alerts, including candle end and observation time. |
| `POST /api/workspace/levels` | Save a symbol, positive price and `support` or `resistance` direction. An identical level is idempotent. |
| `DELETE /api/workspace/levels/{id}` | Remove a manual watch. Previously observed alerts remain in the research history. |
| `POST /api/workspace/start-scanner` | Open a fixed collector script in Terminal on the host Mac. From 15:30 IST through the end of the day the route returns HTTP 409 before opening Terminal. The browser never receives broker credentials. |
| `POST /api/workspace/explain-rule` | Request a generic educational explanation using the host's ChatGPT-authenticated Codex CLI. The request takes no prompt or stock data. A successful result is cached for this server process. |

Mutating routes check the local host and browser origin. The dashboard polls local view endpoints every 30 seconds. These reads never trigger the reanalysis routes. Times carry UTC offsets. The foreground scanner publishes its latest price review in memory. Only archived captures have persistent price inputs. Market data, credentials and local SQLite files are excluded from version control.

The quarterly brief under `nse-quarterly-brief-v2` includes `calendar_check`. This records the date-filtered NSE equity event calendar URL, the local receipt or attempt time, and a status of `checked` or `unavailable`. `window_rows` counts all meeting entries returned for the window. `eligible_rows` counts entries for symbols on the dated stock-options roster. Both are null on failure. Meetings may concern fundraising or another purpose. `unresolved` lists eligible meetings with a possible results purpose or an unspecified agenda that still lack a confirmed notice for the same symbol and date. These require filing review and cause partial coverage. The calendar cannot establish the filing's original publication time. Earlier saved briefs may omit this field. Reloading the tab reads the most recent saved check.

Reanalysis returns `job`, `state` (complete, partial or error), `finished_at`, `message` and, for price-based jobs, `data_cutoff`. Closed sessions, duplicate work or missing prerequisites can return 409. At 15:30 IST collection stops. Price reanalysis reruns the chart and move calculations and evaluates eligible watch levels without requesting new Kite candles. The latest manual review is keyed to its original capture and superseded by a new scan. Price pins and paper signals retain their original evidence. News checks fetch public sources independently of the quarterly brief. An on-demand brief does not cancel a future schedule.

Each activity job includes a `state`, `message`, and nullable `started_at`, `last_published_at`, and `next_at`. The news and paper jobs also return `source_as_of` for the last recorded source check or paper evaluation. Completed, partial, stale and unavailable observations retain their timestamps. A worker reports `running` during an observed operation and may supply `next_at` for an actual scheduled wake. A collector launched before phase reporting can show its process presence and the latest saved result. Its exact phase can remain unknown. An interrupted worker cannot continue reporting a live run after its process dies.

While the desk tab is visible it reads worker status every five seconds after the previous response. The separate view indicator tracks requests through response validation. These checks run independently of the visible tab's existing data refresh. Refreshing the same view keeps the last loaded data and shows the error if the refresh fails. Changing a replay time, stock or study clears any data that belongs to the previous selection.

For the 30 November live session, `cash-level-review-live-v2` validates Friday's stock-specific continuous close using the exchange cash master. A saved scan reassessed from original candles includes `replay_origin` with the original rule and observation time and the dated master source, digest and receipt. Its own `as_of` is the actual reassessment time. A scan can have a complete observed universe and zero evaluated rankings during indicator warm-up. During the initial closing-auction regime the level-screen closing cutoff is 15:15 IST on a regular trading day for the derivative-stock universe.

### Stock review

Both GET routes accept optional `as_of` with a UTC offset. They select a completed scan published by that time on the same IST date. A malformed or future timestamp gives 422. Unverifiable required scan inputs give 503. No order, subscription, collection, paper or model operation occurs. The desk maps `/desk?capture_at=<timestamp>#review/<symbol>` to those pinned reads.

- `at` identifies the saved scan, `end` the completed market interval, `evidenceAt` the original observation cutoff and `analyzedAt` the current calculation. Live responses carry `freshness`. Pinned responses leave it null. The original cutoff applies to offline rechecks as well.
- `data` includes the name, daily high and low references, session candles with receipt times, indicators, completed timeframes, chart and sector ranks with reasons, and company news evidence. `returns` is [since prior final continuous close, rolling 30 minutes] in percent. `group` uses those two windows in order, each [peer mean, peer median]. `sessionPeers` and `peers` exclude the chosen stock. `gap` is the rolling gap to the mean in percentage points. Missing numeric values are null.
- The envelope includes `source`, eligibility time `active`, classification source and time, separate rule versions, corporate actions, Nifty context, dated feed checks, quarterly window, coverage and matching events. A missing reference or a known ex-date can withhold the longer comparison. An empty event list alone carries no assurance of coverage.

## Versioned strategy comparisons

| Local read route | Response |
| --- | --- |
| `GET /api/strategies` | Saved cohorts, revisions, rule and input fingerprints, scan times and blind candidate/outlier navigation. |
| `GET /api/strategies/{cohort}/scan?as_of=…` | Levels, peer-relative candidates, coverage and the separate raw outliers recorded at this stop. Selected candidates carry charts, timeframes, return decomposition and source metadata. |
| `GET /api/strategies/{cohort}/outlier-chart?as_of=…&symbol=…` | Completed same-session candles and timeframe detail for a recorded outlier from the matching local archive. |
| `GET /api/strategies/{cohort}/reveal?as_of=…` | Top picks for both methods and the delayed 30-minute underlying outcomes. Missing or late measurements stay unknown. |
| `GET /api/strategies/{cohort}/summary` | Per-method counts and means plus a comparison restricted to scan times when both methods had a pick. |
| `GET /api/research/shortlist-tests` | Stored December and February holdout aggregates, roster and exclusions, rules, archive source and blind-ledger hash. Returns `studies` and `missing_periods`. A missing local report is explicit, an unreadable or mismatched one yields 503, and this route does no scoring or external requests. The Overall view reads it independently of the older exploratory period selector. |
| `GET /api/research/methods-tests` | Saved January and March study summaries for the existing level screen, matched controls, hourly confirmation and opening-range continuation. Returns `studies` and `missing_periods`. Each study includes rule and archive identification, coverage, method outcomes and paired comparisons. The Overall panel loads summaries when opened. Scan-by-scan forward prices stay in private ledgers. Missing periods are explicit and an invalid report identity returns 503. |
| `GET /api/workspace/relative-moves` | Latest available peer-relative shortlist plus independent sector and Nifty 50 movers, source coverage, timestamps and rule versions. |

Live `sector_outliers` ranks up to five stocks by absolute `sector_excess_pp` of at least one percentage point. Each stock is excluded from its own equal-weight average of at least three other priced members of its broad sector over the same 30 minutes. `sector`, `sector_peer_count` and `sector_return_pct` describe the comparison. `market_outliers` remains ranked independently against Nifty. On both lists `benchmark_return_pct` and `excess_pp` describe Nifty. Missing comparison values stay null. `sector_coverage` reports `compared`, `total`, status, source URL, digest, observation time, message and rule version. The desk only uses dated classifications available at the selected analysis time. A manual review can use a newly received classification without rewriting the earlier capture. The support/resistance peer shortlist and Nifty paper protocol retain their original benchmarks.

Cohort summary, scan and reveal endpoints accept an optional `run_id` fingerprint. Inspecting a raw outlier chart requires that fingerprint and verifies the original archive contents against it. The UI pins the fingerprint on follow-up reads. The ordinary blind scan response excludes later price outcomes. Navigating directly to signals is an event-selected view of a historical ledger. The local CLI builds the ledger explicitly and retains earlier protocol versions across restarts.


## Point-in-time catalyst evidence

`GET /api/workspace/charts` and `GET /api/workspace/relative-moves` accept optional offset-aware `as_of`, selecting the most recent available scan at that instant. For a later news check on the same candles, supply `review_at` or `later_review=true`. Defaults are the current time on a live request and the pinned cutoff on a historical request. Future or reversed timestamps return 422. Each displayed price row includes a `catalyst` object when an observation is available. The HTTP reads use local SQLite.

The assessment includes `move_start`, `move_end`, original price `observed_at`, `rule_version`, Nifty-relative `excess_pp` (nullable), `threshold_pp`, `status`, `reason`, `review_flag`, `coverage_status`, per-source `coverage` and `evidence`. The optional `later_review` includes its own cutoff, source checks, decision and newly available evidence. An explicit source time and a local first-seen time accompany every dated item. The original cutoff on a reconstructed scan is the raw price receipt. Later reviews consider publications through at most 24 hours after the move, and the decision excludes items published at or after the final close. Corrections use the item version known at the requested review.

Statuses are `specific_event`, `general_only`, `no_match`, `insufficient_coverage` and `uncertain`. Review flags are `large_move_general_only`, `large_move_partial_general` or null. The partial flag identifies a large move with routine context inside the available coverage. A stock or Nifty series with missing or late bars leaves magnitude unknown. The strategy handoff records the full rule and a real pinned example. [Strategy status](../strategies/STRATEGY_STATUS.md)

Each new catalyst response includes a nullable `stock_return_pct` for the underlying stock over the move window. The original assessment and each available later review carry their own `news_context` with a kind, label, qualitative impact, explanation and optional source item. The later summary uses the complete item versions visible by its cutoff, including corrections. A search with no timely match is distinct from an unavailable check. News annotations leave price-based eligibility, order and row counts intact. The live desk exposes these rows at `/desk#moves`.

## Local paper tests

`GET /api/research/paper-tests` reads the local paper ledger. The response includes `protocol_version`, `started_at`, evaluation `as_of` and separate `prospective` and `retrospective` cohorts. Each cohort reports observation dates, session count, original signal count and scored, pending, missing or ineligible counts. Method and original-news breakdowns include matured opportunities, active paper positions, gross-positive and cost-positive counts, and mean gross, 5 bp and 10 bp net returns in percent. Flat opportunities incur zero cost. An empty cohort returns zero counts and null means. Missing trial storage returns an empty report, and unreadable storage returns 503. [Protocol and source definitions](../strategies/PAPER_TESTS.md)

## Freshness block

Live reads of `/api/workspace/charts`, `/relative-moves`, `/earnings`, `/alerts` and `/api/research/paper-tests` include `freshness`: `state` (`fresh`, `updating`, `stale`, `failed`, `market_closed`, `not_started`), `data_cutoff`, `analysis_started`, `analysis_finished`, `next_expected` (offset-aware or null), `coverage` (`{done, total}` priced stocks or null), `reason` (null when fresh) and `rule_version`. A pinned `as_of` capture returns `freshness: null`. Rules live in `backend/app/freshness.py` and use the NSE trading-holiday circular for the year.

## AI trade ideas (read-only, Phase 3a)

`GET /api/ideas` returns today's `session`, `ai_enabled`, the chosen `engine` and `model`, `playbook_version`, a `freshness` block (the standard shape; `failed` with the reason when today's latest cycle found a failed scanner, no scan or an error), `today` counts (`candidates`: distinct stocks with an evidence pack today; `analysed`: AI analyses today; `reused`: cache skips summed over today's cycles; `ideas`: ideas recorded today), the latest worker `run` (status, data cutoff, candidates, AI calls, cache skips, errors, exclusions), the latest analysis per stock and setup (each with `sources`: the web links carried by its evidence pack, http(s) only), today's recorded ideas without outcomes, and the `scorecard`. `GET /api/ideas/ledger?limit=` lists recorded ideas, newest first. Each idea has `status` `open` or `graded`, and an `outcome` only once its window has closed and been graded. The scorecard reports ideas, fill rate, win rate, average R, expectancy in R and net % after 5 bp and 10 bp, and the comparison with the rule-only direction, the opposite direction and no trade. It carries "Too few graded ideas to judge" below 30 graded ideas. A missing store reads as empty, and an unreadable store returns 503. These routes make no exchange, broker or model requests. `GET /api/workspace/activity` also reports an `ideas` job from the latest ideas cycle: `unknown` before any cycle, `running`, `complete`, `error` for a failed scanner, no scan or an error, and `stale` when the latest cycle is from an earlier day. `GET /api/ideas/settings` returns `ai_enabled`, the chosen `engine` (`claude-code` or `codex`), the chosen `model` (null means that engine's default) and `engines`, the choices on offer. Claude models are a fixed list. ChatGPT models are the ones Codex lists for the signed-in account in `~/.codex/models_cache.json`. `POST /api/ideas/settings` with any of `ai_enabled`, `engine` and `model` records the engine and model preference for explicit on-demand reviews. Changing settings and opening the desk do not run a model. AI is off by default. The route accepts only a JSON boolean for `ai_enabled`, and an engine and model from the offered list (otherwise 422), and is limited to the loopback desk, like the other local writes (otherwise 403). It returns the same body as the GET, or 503 when the store cannot be saved.

## Opening cutoffs and paper comparisons (16 December)

`GET /api/workspace/relative-moves` adds an independent `opening` block. It carries `rule_version`, `source`, optional `preview` and `windows` keyed by `gap`, `since_open` and `first_15`. The original rolling fields remain unchanged. In particular `peer_universe_size` always counts complete rolling return windows. A zero here says nothing about the number of opening observations.

- Each window contains `status` (available, waiting or unavailable), a message, ISO timestamps `as_of`, `start`, `end`, stock count `total`, comparable count `compared`, inclusive peer gap count `over_1pp`, and two independently ordered lists `sector_top` and `stock_top`. Each holds up to five absolute moves with alphabetical tie-breaking. Missing sector data leaves the stock ranking intact. The first 15 minutes use the first published eligible-rule scan covering 09:30. When it was acquired later the message identifies the delay.
- Rows carry symbol, start/end prices, start and receipt times, signed `stock_return_pct`, sector, other peer count, and nullable `sector_return_pct` and `sector_excess_pp`. A dated sector-source URL, digest, observation time, dated membership and action timestamps accompany the calculation when available.
- Only live unpinned requests before the first full scan can return `preview: true`. These use the current watch's saved provisional quote snapshots, previous Kite close for the gap (unknown prior cutoff, `start: null`), per-row `quote_at` and `last_trade_at`, and packet receipt as window end. No bars are created. Ignore any older top-level rolling scan when previewing. The first-15 window is waiting. The first regular scan uses the verified previous final continuous candle as its gap reference. See [opening research](../strategies/OPENING_RESEARCH.md).

Each completed opening window also carries `evidence_at`, the original observation time, which can precede the saved scan's publication on rechecks. The optional `news` on either list's rows uses `opening-company-context-v1` and the classification version in `classifier_version`. It includes `symbol`, `move_start` (the row's own start), `move_end`, `observed_at`, `original` and nullable `later`. The first-15 window retains its own original evidence cutoff. Provisional quote rows omit this field.

Each note includes `as_of`, `kind` (specific, routine, recap, uncertain, after_move, no_match, incomplete or unavailable), `label`, qualitative `impact`, `reason`, nullable `attention`, `coverage` (complete, partial or unavailable), source `checks` and nullable `lead` with the publication and first receipt times. Both clocks are bounded by the note's cutoff. An explicit `review_at` or `later_review=true` on a pinned request permits a separate later assessment. The default pinned bound is the requested `as_of`. An unchanged assessment and checks omit a duplicate later note. Missing news never removes a price row. The [opening guide](../strategies/OPENING_NEWS.md) explains the 1 pp sector review threshold and strict coverage requirements. No collector or scoring action is triggered by these reads.

`GET /api/research/strategy-tests` reads a separate local ledger. It returns `protocol_version`, source, registration time `started_at`, scoring cutoff `as_of`, `last_scan`, method descriptions, `latest` top-five research rows by method, and `cohorts.prospective` and `cohorts.retrospective`. Each cohort has `opening`, `next` and `later` buckets based on market cutoff. Each bucket contains session counts, methods, `level_filters` and the matched filter rule. The latest screen can repeat names. Scoring counts only the first appearance per stock, method, group and session.

Methods report scored, pending, missing and ineligible counts, session count, positive and net-positive counts, gross and 5/10 bp net percentage means, the opposite side at 5 bp, and equal-day mean and worst day at 5 bp. Matched filters keep all scored level picks as their denominator and compare requiring RSI, a band, or both with the unfiltered baseline. Skips have no return or cost. Empty means are null. `archive`, when present, includes dates, version, sample size and separate period buckets with seven non-sector methods. An absent study is omitted. An unverified historical sample gives `archive_error` without hiding valid scanner comparisons. An unreadable scanner ledger gives HTTP 503.

For `selection_rule` equal to `same-day-random-levels-v1`, each filter's `same_day_random_5bp_pct` is an expected percentage return **per kept pick**. Weight each day's unfiltered net mean at 5 bp by that day's kept count in that cohort and period, then divide by total kept. No resampling is involved. The desk obtains observed per-kept means by multiplying the existing net means by `scored / active`. If no signals are kept, both per-kept results are null. A scored window with all picks skipped still has zero net per original opportunity. Older reports without the selection rule omit the random column. This additional summary leaves the original strategy protocol and stored results unchanged.

The foreground scanner leaves both paper protocols paused. While the session viewer is active, `POST /api/workspace/reanalyze/paper` returns 409. Outside session mode this route can evaluate both protocols from an eligible saved capture, subject to the usual checks. The paper report GET routes perform no collection, retraining, scoring or account actions. Archive construction is an explicit local CLI operation.
