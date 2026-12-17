# Project status

Updated 17 December 2026 (IST).

## Blind chart review on 17 December

Pushed the preceding session viewer, evaluation and documentation changes at `e3a2706` to `origin/main`. Confirmed the remote SHA with `git ls-remote origin refs/heads/main`. Pre-push checks included review of the 133 staged paths, `git diff --cached --check`, the full Python and frontend suites (527 and 142 passing) and a production build into ignored artifacts.

Added [Strategy research → Blind review](http://127.0.0.1:8000/desk#strategies/blind). The [research log](../strategies/RESEARCH_LOG.md#2026-12-17-1029-ist--blind-chart-review-v1) records the design, procedure and limitations. Four different pools of invented charts compare the current desk ranking with exact distance alone. The browser hides the assignments until the fourth round is locked. First-attempt decisions stay in browser storage when available. Practice stays in memory. Users can export the results locally. No scanner, broker feed, model, scheduling or market ranking changes. No human or financial result is inferred from automation.

- Generated the synthetic fixture with `.venv/bin/python -B -m backend.app.review_fixtures > frontend/src/reviewFixtures.json`. Repeating with `| cmp - frontend/src/reviewFixtures.json` was byte-identical. Ran `.venv/bin/python -B -m unittest -v backend.tests.test_review_fixtures` (4 passed) and `.venv/bin/python -B -m unittest discover -s backend/tests -q` (531 passed). The existing `backend.app.pullback_ledger verify --expected-head` command below still verified all 182 entries of the earlier synthetic exercise.
- With Node 24.21.0, ran `npm --prefix frontend run typecheck`, `npm --prefix frontend test -- --maxWorkers=2` (156 passed in 26 files) and `npm --prefix frontend run build -- --outDir "$PWD/artifacts/desk/review-test/build" --emptyOutDir`. After verifying the build, copied the hashed assets and atomically replaced the local desk index, keeping the old index in ignored artifacts. Checked `curl -fsS http://127.0.0.1:8000/desk` against the built index with `cmp`. The signed-in scanner stayed in its original process.
- Ran `node artifacts/desk/review-test/verify.cjs` in isolated Chrome contexts against the local desk at 320, 390, 820 and 1366 px using a non-IST timezone. Verified all rounds, pause and reload, vote gating, concealed labels, export, practice and restoration of the first result. No page errors or horizontal page overflow. Inspected panel screenshots. Targeted axe checks on the intro, active chart and result at 390 and 1366 px reported no violations. Browser checks used loopback GETs only. No physical devices, independent human timing or other browser engines were tested.

## Continuing research across chats on 17 December

Added the [review procedure](../strategies/RESEARCH_RUNBOOK.md) and [research log](../strategies/RESEARCH_LOG.md). Read the last dated checkpoint before resuming. The log distinguishes reviewed historical dates, a sealed synthetic exercise, real prospective work and personal trading records. It includes an observation checklist, a checkpoint template, current blockers and the next offline test. The root `CLAUDE.md` imports the procedure alongside `AGENTS.md` using [Claude Code project memory](https://code.claude.com/docs/en/memory). The repository guidance and handoffs point to both files. Corrected the old scanner claim at the end of `API_CONTRACT.md`.

- Ran `.venv/bin/python -B -m unittest -q backend.tests.test_sector_pullback backend.tests.test_pullback_evaluation backend.tests.test_pullback_ledger backend.tests.test_experiment_log`. All 30 tests passed. Ran both shell blocks in the research log verbatim. `backend.app.pullback_demo` reproduced all five expected synthetic decisions. `backend.app.pullback_ledger verify --expected-head 90a5258e65e1e2b896a9a6c109874235b2008ce3205168f99a924a9a489fe26a --session 2026-01-05` verified 182 synthetic entries and reconstructed the example's selection, confirmation and score. No study was registered or changed.
- Verified the existing historical aggregate through `backend.app.screen_archive.summary_for_desk()` using the log's read-only Python snippet. All 20 populated method and time groups were negative on average at both 5 and 10 bp. The same 6,457 overlapping observations on 65 selected dates count once. This is a reproduction with zero additional market evidence.
- Ran an inline `.venv/bin/python -B` check of both project import targets, handoff references, 19 local Markdown links including anchors, fences and new-file whitespace. Ran `git diff --check`. No external AI session was launched to test instruction loading. Documentation changes only. No scanner, schedule, paper workflow or service was started or changed for this handoff.

## Session viewer, paper grading and prior trend on 17 December

Started the private dashboard and the foreground scanner on this Mac at the user's request. The user completed Kite login in Terminal and browser. The first chart round started at 09:41:27 and published at 09:44:10 for the 09:40 cutoff. It priced 218 of 218 options-listed shares. Sector comparisons covered 210. The next publication was at 09:46:32 for 09:45, again with 218 priced. News sources were checked at 09:41:29. The first-15-minute observation was acquired after sign-in. It cannot support a claim that the result was known at 09:30. Chart ranking needs twenty five-minute bars and first becomes possible after the 10:55 cutoff.

**Personal chart display.** Reviewed [Kite terms](https://kite.trade/terms/) sections 2(a) and 4(b) and retained the [support draft](../strategies/KITE_ACCESS.md). The normal Mac launcher and `kite_capture --universe --watch` now use `session_scanner`. Current price inputs, the fixed opening comparison and previous reference data live in the collector process. An owner-only local socket serves the latest view. The independent public news worker, sector cache and activity markers remain. The scanner skips new broker roster, price archive, paper and alert writes. No AI calls, orders, new data service or schedule. The older diagnostic and saved-data commands are separate and were not run. The 15:30 cutoff remains. Control+C in the scanner Terminal stops the session sooner. Earlier records are preserved. A read-only SQLite count found no rows dated today in `workspace_scans` or `scan_candle_versions`. An abnormal exit can leave a socket filename. No view remains after the process stops and the next collector lock holder replaces the stale socket.

**What changed on the desk.** Opening and rolling lists, sector context, Nifty, news and the chart shortlist read the in-memory display. Saved stock reviews, watch levels, Trade ideas and paper scoring are paused while the scanner is active. Earlier paper reports remain readable. Current session scans cannot be pinned. Old pins continue to use their original evidence. Price-based manual reanalysis rejects the session view. Public news and quarterly brief controls are separate. New [API details](API_CONTRACT.md#private-daily-workspace) cover the flags, response caching and earnings counts.

**What the evidence supports.** [Prior trend and earnings gaps](../strategies/TREND_COMPARISON.md) documents both experiments. Strategy research → Paper tests → Earnings gaps after a rise or fall shows independent past NSE counts on demand. Only 19 of 24 filings could be paired with a prior 20-session sign. Higher openings extended in two of four observations after a rise and three of six after a fall. These are retrospective daily counts, with modeled availability, three issuers and no expectation or surprise data. The separate five-method comparison used 33 synthetic variants on one made-up date. Only 24 had all inputs. Adding trend agreement reduced active cases from 12 to 4 with identical mean per active case by construction. No live rank was changed and no rule earned a recommendation. No option return was tested.

**Trade ideas grading.** The earlier version could count an incomplete session or charge for a non-fill. Version `ideas-grading-v2` checks completed candles and their receipt times, volume, consistency and trading sessions. Missing observations leave comparisons pending. No costs accrue on an abstention or unfilled idea. A held position gapping past its stop exits at the worse open. A favorable entry-bar extreme that might predate the entry needs close confirmation or a later hit. Stop wins a tie. These are simulation conventions. No intrabar execution is established. Repeated comparisons for the same symbol, setup and session count once. Existing ledger rows were left untouched. The current scorecard excludes legacy grades.

### Checks on 17 December

- Used `/usr/bin/open -a Terminal` with the two repository launchers, `lsof`, `ps`, `pgrep`, loopback GETs and read-only SQLite counts. Copied tested hashed assets to `frontend/dist`, retained earlier bundles and the old index under ignored artifacts, and gracefully restarted only the verified loopback dashboard as changes landed. The signed-in foreground scanner remained running through dashboard restarts. Verified the index with `cmp` and the workspace `Cache-Control: no-store` response. Pre-open quotes were tested with fixtures only. The active process started after the open and before the final pre-open and fallback edits. Its next launch will include those edits. No live close or physical-device test.
- Ran `.venv/bin/python -B -m backend.app.earnings_runup --as-of 2026-12-17T00:00:00+05:30` and `.venv/bin/python -B -m backend.app.trend_comparison` with and without `--json`. Ran `.venv/bin/python -B -m unittest discover -s backend/tests -q` with **527 passing** and the existing Starlette httpx warning. The first session test needed a sufficiently early simulated sign-in. Targeted idea tests exposed the fill assumptions above. Corrected and reran. The sealed synthetic ledger remained unchanged. `.venv/bin/python -B -m backend.app.pullback_ledger verify --expected-head 90a5258e65e1e2b896a9a6c109874235b2008ce3205168f99a924a9a489fe26a` verified all 182 entries.
- With cached Node 24.21.0 ran `npm --prefix frontend run typecheck`, `npm --prefix frontend test -- --maxWorkers=2` (**142 passing**, 23 files) and `npm --prefix frontend run build -- --outDir "$PWD/artifacts/desk/session-view/verified-build" --emptyOutDir`. Fixed test navigation timing and accessible table headings before the final passes. `node artifacts/desk/session-view/browser.cjs` checked the served UI in Chrome using local GETs at 320, 390 and 1366 px. Verified three five-stock opening lists, chart view, paused ideas and paper status, both earnings tables against the archive, one study request on expansion, and details. No page errors, alerts or horizontal page overflow. Inspected the study-only images from `node artifacts/desk/session-view/study-layout.cjs`. These diagnostics are local and ignored by Git.
- The 09:50 cutoff published at 09:51:32 with 218 complete rolling moves, 210 sector comparisons and an observed Nifty benchmark. Ran `node artifacts/desk/session-view/rolling.cjs` against the served page. Chrome showed five rows in each rolling view at 390 and 1366 px, with no page errors. The check exercised available chart and news buttons. Verified owner-only socket permissions (0600), new guide links, untracked text whitespace and `git diff --check`. No full cross-browser run.

## Combined opening assessment on 16 December

The [combined assessment guide](../strategies/COMBINED_ASSESSMENT.md) links a standalone, synthetic-only page with 11 fictional openings. It explains when the existing frozen shortlist, prior range, own history, sector, index and company evidence support investigating reversal or continuation, and when to wait. The first review uses the 09:30 close as observed by 09:31. A separate reveal uses 20 completed candles at 10:56. The two functions share no later inputs. No changes to live rankings, paper scoring, data acquisition, server, schedules or existing ledger. No broker or model calls were requested for this exercise.

- Ran `.venv/bin/python -B -m backend.app.combined_demo` and its `--json` mode, then `.venv/bin/python -B -m unittest backend.tests.test_combined_assessment -q` (8 passed). The included 840-case mirrored grid checks expected decisions at level, market and peer thresholds. A separate temporary local diagnostic, `.venv/bin/python -B -m artifacts.desk.combined-assessment.probe`, also checked 30 history boundaries, input order, late evidence and independent indicator arithmetic. It exposed conflicting simultaneous feed receipts, malformed peer inputs, missing later eligibility checks and two different peer groups in the output. Corrected these and reran. The permanent tests cover each issue.
- Ran `.venv/bin/python -B -m unittest discover -s backend/tests -q` (489 passed, existing Starlette httpx warning). Before and after the work, `.venv/bin/python -B -m backend.app.pullback_ledger verify --expected-head 90a5258e65e1e2b896a9a6c109874235b2008ce3205168f99a924a9a489fe26a` verified all 182 entries of the existing sealed synthetic exercise.
- With cached Node 24.21.0, ran `node frontend/build-behaviour.mjs --combined`, `npm --prefix frontend run typecheck`, and `npm --prefix frontend test -- tests/CombinedAssessment.test.tsx` (6 passed). The first unrestricted `npm --prefix frontend test` run had five timeouts and one missing alert in other views. Two full runs of `npm --prefix frontend test -- --maxWorkers=2` passed all 135 tests. Ran `npm --prefix frontend run build -- --outDir "$PWD/artifacts/desk/combined-assessment/test-build" --emptyOutDir` successfully. The running desk's assets were left alone.
- Ran the local Playwright check `node artifacts/desk/combined-assessment/browser.cjs` offline in Chrome 159 with a non-IST browser timezone. Checked all scenarios, time buttons, later disclosures, resets, numbers and page overflow at 320, 390, 768, 820, 1024 and 1366 px. Inspected screenshots, fixed a wrapped time button and reran with a label-height check. No page errors or external requests. Targeted axe checks had zero violations on expanded scenarios 1, 7 and 11 at 320 and 1366 px. No physical device, cross-browser or full browser-suite test.
- Verified local guide links, whitespace and `git diff --check`. The output and one-off diagnostics under `artifacts/desk/combined-assessment/` are ignored by Git. Only synthetic inputs were used for the new rule. The prior news audit established no continuous feed coverage on the comparable dates. A real trial needs permitted data and a separate preregistered assessment. The exercise gives no estimate of accuracy or return.

## Opening news and filing context on 16 December

[Opening news guide](../strategies/OPENING_NEWS.md) covers the three completed opening windows, the synthetic walkthrough and the private timing audit. The new `opening-company-context-v1` note uses dated company evidence for each price interval, preserves the original and separates later source checks and corrections. The sector flag uses an absolute 1 pp gap with at least three peers. The rolling Nifty protocol, chart ranks, paper studies, scanner and collection schedules are unchanged.

- Ran `.venv/bin/python -B -m backend.app.opening_news_audit --as-of 2026-12-16T10:00:00+05:30` against the private read-only RSS archive. Of four dates two had paired usable checks, none established continuous coverage. One matched item was visible at 09:31 and three at 09:50 on 1 December. Two were late discoveries. Both counts were zero on 16 December with incomplete checks. The other two dates lacked an on-time roster. These are feed IDs and say nothing about a price effect.
- Ran `.venv/bin/python -B -m unittest -q backend.tests.test_opening_news backend.tests.test_opening_news_audit backend.tests.test_opening_moves backend.tests.test_workspace_catalysts` (31 passed) and `.venv/bin/python -B -m unittest discover -s backend/tests -q` (481 passed, existing Starlette httpx warning). Reverified the sealed 182-entry ledger with `backend.app.pullback_ledger verify --expected-head` and the original digest below. The first focused run exposed an incorrectly named source in a test fixture. Corrected the fixture to use the brief's source name.
- With cached Node 24.21.0 ran `node frontend/build-behaviour.mjs --news`, `npm --prefix frontend run typecheck`, `npm --prefix frontend test` (129 passed) and `npm --prefix frontend run build -- --outDir "$PWD/artifacts/desk/opening-news/test-build" --emptyOutDir`. A targeted FastAPI TestClient exercise used isolated fictional SQLite captures to verify the original, pinned review and later capture. Chrome 159 Playwright checked these responses in the built dashboard and the standalone demo at 320, 390, 768, 821, 1024 and 1366 px. Inspected screenshots, widened the expanded news view and reran. The demo includes both fictional checkpoints in its script. The 09:31 check asserts that later information stays out of the rendered app. No physical-device or full browser-suite run.
- Checked the loopback activity, listener, processes and existing launcher. After a read-only preflight, copied the tested hashed assets into `frontend/dist`, kept the previous index under ignored artifacts, gracefully restarted only the verified dashboard server via `/usr/bin/open -a Terminal "$PWD/Open Research Desk.command"` and verified the served index. The original scanner process remained active. Chrome checked live and pinned `/desk#moves` locally using only GETs, including both top-five lists, the three windows and expanded evidence. At the 09:31:31 original first-15 capture all five sector leaders had partial searches with no timely match. No new collection, sign-in, model, paper or order action was requested. Ran `git diff --check` and checked guide links and new-file whitespace.

## Individual stock behaviour and quarterly opening gaps on 16 December

[Stock behaviour](../strategies/STOCK_BEHAVIOUR.md) links two independent, local HTML pages. The 09:15–09:30 comparison uses four fictional stocks and synthetic peer histories. The separate daily study reuses the private earnings archive for HDFC Bank, Infosys and TCS. No live ranking changes, scanner restarts, new broker requests, paid model calls or orders. Both generated pages are ignored by Git. The earnings page contains private observations.

- Ran `.venv/bin/python -B -m backend.app.behaviour_demo` and its `--json` mode. The two fictional 3% gains differed from their peers by 2.80 and 0.40 pp. The sparse history gave no unusual-move label. Added regression checks for exact ratio boundaries, missing and late observations, release evidence, ex-dates and eligibility.
- Ran `.venv/bin/python -B -m backend.app.earnings_behaviour --as-of 2026-12-16T09:31:00+05:30` with and without `--events`. Verified the saved ID, two input digests, 24 events and original summaries. Independently recomputed the changes and classifications in Python from the archived daily price pairs. Of 23 measured releases, two gaps were small, 11 extended, two changed little, two partly retraced and six fully retraced. One in-session release stayed unmeasured. The daily sample cannot validate the intraday rule, a causal explanation or an option outcome.
- Ran `.venv/bin/python -B -m unittest -q backend.tests.test_stock_behaviour backend.tests.test_behaviour_examples backend.tests.test_earnings_behaviour` (21 passed) and `.venv/bin/python -B -m unittest discover -s backend/tests -q` (463 passed, existing Starlette httpx warning). Rechecked `.venv/bin/python -B -m backend.app.pullback_ledger verify --expected-head 90a5258e65e1e2b896a9a6c109874235b2008ce3205168f99a924a9a489fe26a` with all 182 original entries intact.
- With cached Node 24.21.0, ran `node frontend/build-behaviour.mjs` and `node frontend/build-behaviour.mjs --earnings --as-of 2026-12-16T09:31:00+05:30`. Ran `npm --prefix frontend run typecheck`, `npm --prefix frontend test` (123 passed) and `npm --prefix frontend run build -- --outDir "$PWD/artifacts/desk/stock-behaviour/test-build" --emptyOutDir` successfully. The running desk bundle was left alone.
- Targeted Playwright checks in Chrome 159 opened both files offline at 320, 390, 768, 1024 and 1366 px. Checked selectors, all three profile panels, the method disclosures, all company buttons, the classifications and all three displayed returns for each of the 24 releases against the command output. Inspected desktop and mobile screenshots. No horizontal overflow, network requests or page errors observed. No full browser suite or physical device checks. Real intraday profiles still need a permitted point-in-time dataset.

## Offline opening conditions study on 16 December

[Opening conditions](../strategies/OPENING_CONDITIONS.md) documents the new `opening-conditions-v1` labels, `opening-condition-breakdown-v1` diagnostic and offline interactive walkthrough. The labels separate direction from opening range, distinguish overnight gaps from intraday paths and compare a stock with both its frozen peers and a separate index. The chart uses fictional values. No market outcome, profitability or causal claim follows from the examples.

- Ran `.venv/bin/python -B -m backend.app.condition_study` and its `--json` mode. The 60 synthetic dates covered ten distinct openings. Twenty-four dates involved a choice between candidates. Six lacked benchmark data. Reconciled session and selection counts across all three market groupings and checked source labels in Python. This is separate from the earlier sealed study with identical openings. `.venv/bin/python -B -m backend.app.pullback_ledger verify --expected-head` with the original digest verified all 182 entries before and after this work.
- `.venv/bin/python -B -m unittest -q backend.tests.test_market_conditions backend.tests.test_condition_examples` passed 12 tests. `.venv/bin/python -B -m unittest discover -s backend/tests -q` passed 442 tests with the existing Starlette httpx warning. With cached Node 24.21.0, `npm --prefix frontend run typecheck`, `npm --prefix frontend test` (117 tests) and `npm --prefix frontend run build -- --outDir "$PWD/artifacts/desk/opening-conditions/test-build" --emptyOutDir` passed. Ran `node frontend/build-conditions.mjs` for the standalone HTML. No changes to the active desk bundle or server.
- A targeted Chrome Playwright check used the generated file over file://, switched all ten cases and chart times, and checked horizontal overflow at 320, 390, 768, 1024, 1121 and 1366 pixels. Inspected desktop and mobile screenshots, fixed axis label wrapping and reran. No network requests or page errors. No full browser suite or physical device testing. Verified local links, new file whitespace and `git diff --check`.
- The thresholds are experimental. Labels are computed and checked in memory. A real trial still needs an approved data source and pre-outcome records for the new conditions. Neither a live filter nor a new model or broker request was initiated. Existing scanner and sealed files were left alone.

## Saved synthetic experiment on 16 December

The [experiment record](../strategies/RESEARCH_PLAN.md#checking-the-saved-experiment) now persists an offline synthetic example in `private-data/strategies/synthetic-pullback-ledger-v1.sqlite3` with a separate `.receipt.json`. The journal enforces append-only updates, one writer per prior digest and one final seal. The domain layer pins the registered calendar, code fingerprints and settings, separates simulated and real local timestamps and recomputes the stored shortlist, confirmation, outcome and report on reopen. Commands for the new ledger accept only the synthetic exercise. No dashboard changes, broker calls, scheduled jobs or new live research were initiated. Existing checkout changes and scanner processes were left alone.

- Ran `.venv/bin/python -B -m unittest -q backend.tests.test_experiment_log backend.tests.test_pullback_ledger` (13 passed) and `.venv/bin/python -B -m unittest discover -s backend/tests -q` (430 passed, existing Starlette httpx warning). Covered interruption and resume, competing writers, duplicate and out-of-order stages, protocol drift, conflicting evidence, incomplete data, missed dates, receipt mismatch, truncation and direct edits. No frontend tests in this backend-only step.
- Ran `.venv/bin/python -B -m backend.app.pullback_ledger demo` and `.venv/bin/python -B -m backend.app.pullback_ledger verify --session 2026-01-05`. The saved 60-day fictional exercise had 182 entries and an inconclusive result. Verified the original digest with `verify --expected-head` and confirmed an all-zero digest failed. Reran the demo. `shasum -a 256` before and after confirmed both files unchanged. `ls -l` showed mode 0600 and `git check-ignore` verified both files are ignored. Ran `git diff --check`.
- This is a software check. A separate trusted receipt or external timestamp is still needed to establish stronger evidence against whole-file replacement or backdating. A local sidecar alone cannot prove a live commitment. No real-data adapter, permission change or claim of trading performance.

## Offline evaluation of the opening sector rule on 16 December

Implemented `opening-sector-pullback-study-v1` in [pullback_evaluation.py](../backend/app/pullback_evaluation.py). The existing selector now records how many stocks had at least three peers. Lack of any comparable group and a verified empty selection have different outcomes. The evaluator checks the review against both inputs and uses the first observed six five-minute bars per original pick from 09:35 through 10:05 IST. The last permitted receipt is 10:10. It keeps whole days paired across controls, reports missing coverage and withholds aggregate performance until the 60 planned sessions have elapsed. It requires 54 complete sessions and 20 with a choice among stocks. Primary comparisons at 10 bp face a separate best-day removal and a whole-week resampling check. The strongest possible result calls for independent replication.

**Synthetic software checks only.** The [research plan](../strategies/RESEARCH_PLAN.md) documents the rules and future, separate Nifty 50 and Bank Nifty research. No live or historical dataset was tested in this step. The calendar, registration time, completeness and timestamps are supplied to pure in-memory functions. A permitted source, independent calendar and roster checks and durable pre-outcome commitments are still needed for market evidence. No change to the existing scanner, dashboard, schedules or trading logic. No broker requests or paid services were initiated by this work.

- Ran `.venv/bin/python -B -m backend.app.pullback_demo`. All five fictional scenarios returned the designed statuses. The first ten sessions remained in progress. An exceptional day and an adverse control both failed. Uneven weeks returned inconclusive. Only the favorable control reached replication required.
- Ran `.venv/bin/python -B -m unittest -q backend.tests.test_sector_pullback backend.tests.test_pullback_evaluation backend.tests.test_pullback_demo` (20 passed) and `.venv/bin/python -B -m unittest discover -s backend/tests -q` (417 passed, existing Starlette httpx deprecation warning). An independent inline Python enumeration of all gap directions and inclusion sets for one through five fictional picks at both costs verified 2,728 combinations of the confirmed, random and direction-matched daily arithmetic. Ran `git diff --check`. No frontend edits or browser tests in this step.

## Selection audit, sector pullback hypothesis and Kite review on 16 December

The [research plan](../strategies/RESEARCH_PLAN.md) records the audit, the candidate, controls and proposed 60-session decision gate. The [Kite review](../strategies/KITE_ACCESS.md) includes official links, a request estimate and an unsent support draft. Current terms raise unresolved questions about keeping API data, using it for hypothetical scoring and sharing data with model services. Recommend pausing further Kite-fed archiving and paper work while clarifying rights. The already-running scanner, its local helper, records, opt-in AI setting and existing schedules were left alone. The scanner continues to run its existing workers while active. This pass initiated no Kite requests, external model calls through the app, new subscriptions, order actions or new scheduled jobs.

- Added `same-day-random-levels-v1` to the read-only matched-filter report for each sample and window. The UI distinguishes results per retained pick, exact expectation under random selection with each day's count fixed, and results per original opportunity. Existing frozen selections and scoring versions are unchanged. Read-only Python checks of the private archive found 6,457 scored records, 4,233 distinct symbol and entry pairs, 1,959 distinct entry times and 65 sessions. Independently recomputed all 12 rows from the paired ledgers and verified retained counts, per-kept 5 and 10 bp means and the day-matched expectation to 1e-10. All nine non-baseline filters had negative average per-kept returns at 5 bp. These are exploratory cash returns on previously studied dates.
- Added `opening-sector-pullback-v1` as an isolated two-stage function with synthetic tests. It is not wired to the scanner or a return evaluator. No dated historical sector sample was available for the pilot. A future adapter must establish full universe coverage, input provenance, actual commitment times and permitted usage. The AI history tool now rejects days outside 1–60 including zero, which previously returned every row. Follow-up intervals must be positive integers. Updated tool instructions and prompt version to `ideas-prompt-v2`. No external AI service was tested.
- Ran `.venv/bin/python -B -m unittest -q backend.tests.test_screen_archive backend.tests.test_session_screens` (15 passed), `.venv/bin/python -B -m unittest -q backend.tests.test_sector_pullback` (5 passed) and `.venv/bin/python -B -m unittest discover -s backend/tests -q` (402 passed on the final run). The existing Starlette httpx deprecation warning remains.
- The Homebrew Node 25 executable failed to load libsimdjson. Used cached Node 24.21.0 on the command PATH without changing system packages. Ran `npm --prefix frontend test -- tests/StrategyComparison.test.tsx` (6 passed), `npm --prefix frontend run typecheck`, `npm --prefix frontend test` (116 passed) and `npm --prefix frontend run build -- --outDir "$PWD/artifacts/desk/selection-check-20261216/dist" --emptyOutDir` (passed). Copied built assets and switched the local index while retaining older assets. Verified the loopback server PID, working directory and idle status before restarting only the desk via `/usr/bin/open -a Terminal "$PWD/Open Research Desk.command"`. Repeated the desk restart after the history tool fix. Loopback GET checks confirmed the API rule for all three samples. Checked the original scanner and helper PIDs remained active.
- A targeted Node Playwright walkthrough in Chrome verified the historical RSI row in all three windows, the Replay and Forward switches and page width at 1366, 960, 768, 390 and 320 px on the restarted desk. Inspected desktop and mobile captures locally. No errors or overflow in that walkthrough. No full browser suite, physical device tests, new market study or options data test. Checked local research document links and ran `git diff --check`. Earlier working-tree edits remain in place.

## Opening moves and time-of-day research on 16 December

The initial checkout had local work in this status file. Preserved it. [Opening research](../strategies/OPENING_RESEARCH.md) describes the windows, research rules, costs, selected outcomes and limitations. The existing chart screen, Nifty/news paper protocol, AI settings and manual execution remain separate.

- An early, user-started full-universe watch now prepares the roster before the open. It can batch provisional quotes using the existing sign-in between 09:15 and 09:20. No simulated bars or paper positions are created from those quotes. After the first completed scan, **Live moves & news** offers opening gap, since open, first 15 minutes and the original rolling 30 minutes. The three new rankings support sector and raw stock moves. Pinned links preserve the price cutoff for the chart and news.
- Nine independent paper screens and three candle-end periods use the new private ledger `private-data/strategies/paper-tests.screens.sqlite3`. A separate exploratory comparison checks fixed indicator masks on the same level picks. The daily worker and manual paper evaluation share a lock. An offline comparison never turns into a forward signal just because it is rescored.
- Ran `.venv/bin/python -B -m backend.app.screen_archive` twice over the four verified historical samples. The second run reproduced the immutable artifacts. Ledger SHA-256 `53448359b89b33c7756287ae61e88fb7e89cc4861f5dc91d5638e59c905aaa09`, outcomes `033ae3efd7dcef974105312a47952aa6720812aa83dc48926ba7812ddce45f84`. A separate CSV and Python check covered original as-of membership, volume and outcome arithmetic. Across 65 previously studied sessions and up to 12 names, 6,457 of 6,560 observations scored, 102 did not fit the session and one lacked a candle. Every populated main method and time combination averaged below zero after 5 bp. Two opposite directions were positive at 5 bp and zero were positive at 10 bp. These are overlapping cash-stock observations with modeled availability. No dated sector classification was available for these samples. There is no untouched holdout, executable fill study, option return or evidence of a reliable edge.
- `.venv/bin/python -B -m unittest discover -s backend/tests -q` first found one existing late-login timing regression. Preserved the wait when under 30 seconds remain before the 09:20 boundary. The final suite passed 395 tests including eligibility, stale and future inputs, pre-open timing, explicit failures, cohort registration, controls and historical archive integrity. The existing Starlette httpx deprecation warning remains. Node 24.21.0 ran `npm --prefix frontend test` with 115 tests passing. `npm --prefix frontend run build -- --outDir "$PWD/artifacts/desk/study-check-20261216/dist" --emptyOutDir` passed typechecking and Vite production build. Repeated the test and build after the final changes. Copied the hashed bundles and replaced the local index, keeping old assets available to already-open tabs. `git diff --check` passed.
- Used read-only SQLite and `.venv/bin/python -B` to check the early comparisons and trial replay before running `paper_trial.run_once` with the daily deadline. The new protocol was registered at 09:40 IST. Confirmed the local server command, checkout and listener with `ps` and `lsof`, then restarted just the dashboard with `/usr/bin/open -a Terminal "$PWD/Open Research Desk.command"`. The existing signed-in scanner stayed running. It had loaded the older paper worker, so an ignored local helper `artifacts/desk/study-check-20261216/follow_scanner.py` checks for new saved publications only while that scanner is active on 16 December, exiting with its process or by 15:30. It uses the paper lock and no external calls. The next normal scanner start uses the integrated evaluator. No recurring schedule was created.
- Python loopback reads of the desk, activity, brief schedule, relative moves and both paper reports returned 200. The one-time brief remained off. The 09:45 capture had 218 prices and 210 peer comparisons. A loopback POST to `/api/workspace/reanalyze/paper` at 09:46:55 returned 200. The before/after counts matched including 52 pending forward signals. Outcomes had not matured at this check.
- A targeted headless Playwright walkthrough of the rebuilt desk via Node and Chrome 159 verified the pinned 09:20 capture, sector/raw ordering, opening gap, frozen 09:30 review link, stock review, earlier rolling Nifty switch, all three samples and periods, matched filters and the five latest sector hypotheses. No page errors or HTTP errors were observed in the final walkthrough. Checked horizontal overflow at 320, 390 and 1366 px and inspected screenshots locally. The full browser suite, physical devices and tomorrow's actual 09:15 quote response were not tested. Quote batching and fallback were tested with synthetic packets. No additional paid feed, model invocation or order action was used.

## Historical stock behaviour and live confirmation on 16 December

Ran the private exploratory check `.venv/bin/python -B artifacts/desk/steel-check-20261216/compare.py` twice. The script verified archive hashes, consecutive session links, stock-option sides, underlying references and saved ex-date calendars. The January, February and March archives gave 47 paired changes over three discontinuous windows. Checked the six descriptive summary rows against the private note. No post-signal performance, seasonal effect or directional advantage was tested. Simultaneous daily reference changes cannot be used as same-day trading signals. Historical receipt times are unavailable.

Read-only SQLite queries checked the number of scored forward observations, earnings coverage and two Infosys sessions. The local desk's existing ranking rules, database contents and schedules were left unchanged by this study. At 09:20 IST a loopback GET to `/api/workspace/activity` reported the signed-in scanner collecting the first candles and the paper worker between evaluations. No new collection or AI job was started for this comparison.

## Paper-test evidence review on 16 December

Read the active forward cohort with `.venv/bin/python -B` and a read-only SQLite connection. At 09:09:28 IST, the independently selected rows summarized with `paper_trial.summarize` matched the prospective cohort in `paper_trial.report()`. Of 225 forward signals, 184 were scored on three dates at 64 distinct entry times, 28 had incomplete price sequences and 13 did not fit the holding period. The 95 retrospective signals stayed separate. All scored signals had partial news coverage. No December 16 price window had started.

Built a one-time, offline report of aggregate results under the ignored local `artifacts/desk/` directory. In Chrome, checked the date exclusion, cost assumptions, daily method comparison, sort, reset and a separate synthetic frequency example. The news-filtered reversal averaged +0.030% per opportunity at 0.05% assumed cost and −0.017% at 0.10%. Removing 14 December yielded −0.019% at 0.05%. These simulations concern 30-minute cash-stock outcomes. Three sessions cannot establish a reliable edge. No new strategy, daily schedule, model call or change to live scoring was introduced. The temporary preview server was stopped. The normal scanner remained signed in and waiting for the first completed candle at 09:11 IST.

## Morning launch on 16 December

At 09:03 IST, `/usr/bin/open -a Terminal "$PWD/Open Research Desk.command"` started the local dashboard. The desk, activity, stock list and schedule returned HTTP 200. A single loopback POST to `/api/workspace/start-scanner` returned 200. The collector lock was held and `pgrep` showed one scanner and one dashboard. Activity reported “Waiting for Kite sign-in” and news collection running. There was no current-session price scan yet. The last saved chart publication was on 14 December. The one-time quarterly schedule remained off. This check did not verify sign-in or fresh candles.

## Market close and manual shutdown on 14 December

At 16:57 IST, local GETs for activity, charts and brief-schedule showed no running jobs and no pending alarm. The last 218-stock capture covered the 15:25 candle, published at 15:27:17. The last paper evaluation was recorded at 15:29:58. The collector lock was free and no scanner process was present. A stale chart status describes the saved inputs and cannot by itself prove a process has exited.

Checked the working directory, exact uvicorn command and listener with `lsof` and `ps`. Sent SIGTERM to this checkout's detached loopback dashboard only. At 16:58 IST the process was gone, `lsof -nP -iTCP:8000 -sTCP:LISTEN` found no listener, and the [README process check](../README.md#starting-stopping-and-checking-the-desk) found no matching workers. `.venv/bin/python -B scripts/install_morning_brief.py status` returned off. No login, new scan or live interruption test was performed. The manual stop instructions follow the existing interrupt handler and worker shutdown code.

## Stock review and assessment of Trading Intelligence Kit v1.0

The checkout started clean on main. I inspected the nine ZIP files using Python's `zipfile` without executing the included code or importing example positions. [Stock review](../strategies/STOCK_REVIEW.md) describes the new tab, the kit comparison and the proposed follow-up tests.

Open `/desk#review` or follow a symbol from a chart, mover, watch level, quarterly notice or trade idea. A name or ticker selects any option-eligible cash stock in the dated roster. The two read-only stock-review routes reconstruct the original scan using stored candle versions, receipt times, dated membership, corporate actions, prior-session proof, sector membership, news and quarterly filings. Reanalyze repeats the local calculation against the latest saved scan. The tab does not initiate collection or AI, create a journal, alter the shortlist, or add chosen stocks to paper tests. A replay link is offered explicitly before the first scan when a previous session is available.

Checks on this checkout

- `.venv/bin/python -B -m unittest discover -s backend/tests -q` passed 370 tests, including eight synthetic stock review tests. Starlette emitted its existing TestClient httpx deprecation warning. Node 24.21.0 ran `npm --prefix frontend test` with 104 passing tests and `npm --prefix frontend run build` successfully. `zsh -n 'Open Research Desk.command'` and `git diff --check` passed.
- A separate read-only Python calculation checked all 218 symbols at the 13:10 IST cutoff published at 13:11:31 IST on 14 December. The common stock fields, completed timeframe results and candle counts matched. Both computations use existing desk rules and the same local observations. This checks consistency and does not independently verify the feed.
- Verified the checkout, command and port with `lsof` and `ps` before restarting only the loopback uvicorn server on port 8000. Python `urlopen` checks returned 200 for the desk, stock list, current and pinned UNIONBANK reports, activity, chart, alerts, earnings and one-time schedule. An ineligible symbol returned 404. The schedule remained off. No scanner restart, model invocation or broker request was needed for the review.
- Bundled `frontend/src/stockReviewData.ts` with the installed esbuild in a temporary directory. A `node --input-type=module` read through that client against the pinned loopback endpoints verified all 218 symbols, the capture identity and 47 five-minute candles per symbol (10,246 candles, zero rejected reports).
- In Chrome, searched Union Bank, confirmed the exact symbol among two company matches, reanalyzed, pinned the original scan, switched the peer method and hypothesis, inspected the source panel, timeframes and research question, then opened a ranked mover and returned to the unranked bank. The screenshot is local under ignored `artifacts/desk/`. The full Playwright suite and separate mobile-browser tests were not run.

The saved Union Bank observation had a large decline since the prior session but a rolling sector gap within the one-point threshold. It had already crossed the prior low. At this cutoff the broad Financial Services comparison included 54 other stocks. News coverage and the quarterly brief were partial. No cause, matched public-sector bank result, fundamental valuation, option pricing, trading performance or profitability was established. A previously ranked stock can have an unavailable chart comparison in older replays if the prior continuous-close evidence cannot be reconstructed. Later manual sector reranks or news checks can differ from the original scan.

## Sector comparisons, one-time brief and reanalysis on 14 December

Live moves now opens with the five largest absolute gaps of at least 1 percentage point over 30 minutes against same-sector peers. Each stock needs three other eligible measured stocks in its broad Nifty 500 sector. These equal-weight comparisons use the dated classification stored locally with its source, digest and observation time. They are not industry index returns. The independent Nifty 50 list remains available. Neither list changes the historical results, existing paper methods or trade-idea rules.

The local desk now separates each section's analysis time, input cutoff and job status from page loading. Reanalyzing price data uses saved candles for charts, movers and eligible alerts. News, quarterly results, paper tests and trade ideas have separate actions. The scanner continues to collect completed candles, check public feeds and score paper observations during an owner-started session. The quarterly check uses public sources independently. Trade ideas runs on demand. An AI review requires both the enabled subscription setting and an explicit request. No order routes were added.

Removed the legacy daily alarm with `.venv/bin/python scripts/install_morning_brief.py uninstall`. A loopback PUT scheduled a temporary 15 December 06:18 IST check with news. Verified the macOS registration with `launchctl print`, the activity and earnings times through the API, then cancelled via DELETE and confirmed both the plist and loaded job were gone. `.venv/bin/python scripts/install_morning_brief.py status` reported off. The automatic firing and late-wake behavior were exercised with a simulated scheduler. A real scheduled collection was not left pending. Read-only SQLite checks found one saved brief each day from 7 through 14 December, five partial and three unavailable. The 14 December morning check found no confirmed notices with incomplete coverage.

Checks on this checkout

- `.venv/bin/python -m unittest discover -s backend/tests -q` passed 362 tests. The installed Starlette TestClient warned about its httpx dependency. Isolated tests and temporary copies covered manual price, paper and local ideas checks. No live AI inference was requested.
- Node 24.21.0 ran `npm --prefix frontend test` with 86 tests passing and `npm --prefix frontend run build` successfully. `zsh -n 'Open Research Desk.command'` and `git diff --check` passed.
- Verified the checkout and listener with `ps` and `lsof`, then restarted the local uvicorn API on 127.0.0.1 port 8000 without restarting the scanner. HTTP reads returned 200 for the desk, activity, charts, movers, schedule, earnings, alerts, paper report and all three ideas reads.
- In Chrome, switched the benchmark, opened the news evidence, checked the schedule form and linked alerts, and reanalyzed the 11:40 price capture at 11:43 IST. The rankings stayed visible while the scanner ran. The 11:45 candle set appeared at 11:46 IST with 210 of 218 sector comparisons and four qualifying gaps. These are observations of the live screen, with partial news coverage. No profitability or causal inference was tested. The full Playwright suite was not run.

## Local desk availability on 14 December

`lsof -a -p 69197 -d cwd -Fn` confirmed the existing loopback server was running from this checkout. `curl -fsS --max-time 5 http://127.0.0.1:8000/desk` returned the research desk HTML. Python `urlopen` checks returned HTTP 200 and parsed JSON for `/api/workspace/activity` and `/api/workspace/charts`. These checks covered local availability only.

At 09:48 IST, read-only `urlopen` checks on port 8000 returned HTTP 404 for `/api/ideas/settings`, `/api/ideas` and `/api/ideas/ledger`. Its `/openapi.json` listed no ideas routes, while the current `backend/app/main.py` registers the ideas router. The chart response was stale, last published on 1 December, with 0 of 218 stocks screened (33 price request failures and 185 cycle deadlines). Activity reported stale news and partial quarterly coverage. These observations describe the running server at the time of review.

At 09:58 IST, checked the working directories, listener ownership and uvicorn command lines with `lsof` and `ps`. Gracefully stopped the old API and the duplicate desk on the Kite callback port, then started `.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`. All three ideas reads now return HTTP 200. A temporary loopback socket bind on port 8765 succeeded. No broker login or authenticated capture was run. The chart API reported collection had not started today.

The launcher now checks for the ideas settings API. The model selector distinguishes loading, settings unavailable and confirmed Off. The chart page offers scanner login next to freshness when the day's scan has not started. With Node 24.21.0, `npm --prefix frontend test` passed all 79 tests and `npm --prefix frontend run build` succeeded. A Playwright check in Chrome verified the confirmed Off selection, visible scanner login and ideas ledger on the running desk. `zsh -n 'Open Research Desk.command'` and `git diff --check` passed.

## Phase 4: the Trade ideas tab (4 December)

`git status` at the start was clean, at commit `6d895fa`.

### Changes

**New files:**
- `frontend/src/components/TradeIdeas.tsx` and `TradeIdeas.module.css`
- `frontend/src/ideasData.ts`
- the tests `frontend/tests/TradeIdeas.test.tsx` and `ideasData.test.ts`, with the fictional `ideasFixtures.ts`
- `backend/tests/test_ideas_routes.py`

**Edits to existing files:**

The intended edits:
- `ResearchDesk.tsx`: the `panels` entry, the import, and one render branch for the panel.
- The `ideas` activity job: a line in `workspace_activity.py`, the job name in `collectorActivity.ts`, and `#ideas` mapped to it in `ActivityBar.tsx`.

Also needed:
- `test_workspace_activity.py` and `activity.test.tsx` now list the new job.

**Backend, inside `backend/app/ideas/routes.py`:**
- `/api/ideas` now returns:
  - a freshness block, built with `freshness.intraday` from the latest run, and shown as failed with its reason after a scanner failure;
  - `today` counts;
  - the engine and model;
  - source links for each analysis.
- `activity_status()` feeds the desk activity bar.

### The tab

**Header:**
- the Freshness component;
- an on/off AI switch (`role="switch"`) and the engine name;
- the "Today: N candidates · M analysed · K reused from cache · J ideas" line;
- the scorecard strip, showing "Too few graded ideas to judge (n of 30 graded)" while under 30.

**Cards:**
- **Order:** actionable first, then by confidence and reward to risk.
- **Contents:**
  - symbol and a Long/Short badge;
  - setup, confidence, and a "Watch only" tag with the rule note when the idea is not actionable;
  - entry zone or trigger, stop, targets, reward to risk, expected move, timing and time stop;
  - three reasons for and two against;
  - "Invalidated if";
  - a "Checks the AI ran" disclosure with the tools called, checks, rule notes, cutoff and engine;
  - source links and a chart link.

**Below the cards:**
- **Watch / no trade:** a collapsed list with one-line reasons. Failed analyses show their error there.
- **Ledger:** a table of past ideas. An open idea shows "Open · shown after the time stop" and no outcome.

**Empty and failed states, each stated explicitly:**
- worker not run yet;
- "Scanner failed";
- an error;
- no scan today;
- "No candidates passed the filters since 09:45" (plus "AI off.");
- "AI off" with N candidates waiting;
- no actionable ideas;
- the tab or the ledger could not be loaded.

### Checks

| Command | Result |
|---|---|
| `.venv/bin/python -m unittest discover -s backend/tests -q` | 337 tests, OK |
| `npm --prefix frontend test` | 12 files, 78 tests passed |
| `npm --prefix frontend run build` | built |

### Browser checks

The checks ran in Chrome with Playwright (`scratchpad/check_ideas.cjs`), against a scratch server on port 8766 with a scratch ideas store. The user's desk and real store were not used. There were two modes:

- **Live API:** the real API on that server, at 320, 390 and 1440 px.
  - The tab shows Not started and "The ideas worker has not run yet".
  - There is no horizontal overflow.
  - At 1440 px, the AI switch was reached by keyboard focus and toggled on and off with Space.
- **Mocked API:** `/api/ideas` and `/api/ideas/ledger` were replaced in the browser with fictional fixtures (symbols `FICT*`) at the same widths.
  - Two cards appear, in the right order.
  - The disclosure and the watch list open.
  - There is no horizontal overflow.

**Two bugs were found and fixed by these checks:**
- **Keyboard focus:** the switch was `disabled` while saving, which dropped keyboard focus, so a second key press did nothing. It now stays focusable with `aria-busy`, and repeat presses are ignored while it saves. A unit test checks focus.
- **Page width:** the ledger table's no-wrap columns widened the tab's grid column, so at 320 px the page laid out 1263 px wide. The grid column is now `minmax(0, 1fr)`, and the table scrolls inside its own region.

### Limitations

- **Chart link:** it opens the Chart shortlist tab, not the stock itself. The shortlist has no anchor for a single stock, and adding one would edit `ResearchDesk.tsx` beyond the `panels` entry.
- **Two AI controls:** the tab's AI switch and the top-bar model dropdown are separate controls. The dropdown does not poll, so it may show the old on/off state until the page is reloaded.
- **"Candidates" count:** it counts distinct stocks with an evidence pack today, which includes stocks the AI never analysed.
- **No real data in the tab yet:** the worker is not running, so the tab has only been seen with an empty real store and with fictional mocked data.
- **Full-page screenshots:** the sticky activity bar appears mid-page in them. This is a screenshot artefact.

## AI engine and model switch (4 December)

The owner asked for a dropdown at the top of the UI to choose Claude or ChatGPT, with any model, at any time.

### Settings

- **Setting names:** the settings table now holds `engine` and `model` as well as `ai_enabled`. The default is Claude with its default model, and AI stays off.
- **Routes:** `GET /api/ideas/settings` and `POST /api/ideas/settings` (local only) read and change all three.
- **Checks on save:** the engine and model must come from the offered list.

### ChatGPT engine

`CodexEngine` follows the `workspace_tools.py` pattern:

- the run is refused unless `codex login status` reads "Logged in using ChatGPT";
- `--sandbox read-only`, with web search off and the shell, exec, apps, plugins, hooks and multi-agent features off;
- the run is ephemeral and ignores the user's config and rules;
- the environment holds only `HOME`, `PATH`, `TMPDIR` and `LANG`, so no `OPENAI_API_KEY` is passed on;
- the prompt is sent on stdin and the answer is read with `-o`.

### Models

- **ChatGPT:** models come from Codex's own local cache, listing those marked `visibility: list` (eight at the time of writing).
- **Claude:** models are a fixed list of Opus 5.5, Sonnet 5.5, Haiku 5.5 and Fable 5.2.

### Probes, one call each, on this Mac

- **Codex 0.173.0-alpha.4.1, `-m gpt-6.2-sol`:** returned `{"ok": true}` in about 5 s.
- **Claude, by model:**

| Model | Result |
|---|---|
| `--model claude-opus-5-5` | `{"ok": true}` |
| `--model claude-sonnet-5-5` | `{"ok": true}` |
| `--model claude-haiku-5-5` | `{"ok": true}` |
| `claude-fable-5-2` | "You're out of usage credits" on this subscription |

Fable 5.2 is still listed. If it is chosen, analyses fail with that message.

### UI

`EngineSwitch` sits in the activity bar at the top of the live desk. Its "AI model" dropdown offers Off, then Claude models, then ChatGPT models. Choosing a model switches AI on with that engine and model; Off switches it off. A failed save keeps the previous choice and shows the reason.

### Checks

| Command | Result |
|---|---|
| `.venv/bin/python -m unittest discover -s backend/tests -q` | 325 tests, OK |
| `npm --prefix frontend test` | 11 files, 70 tests passed |
| `npm --prefix frontend run build` | built |

**Browser check:** the browser check ran against a scratch server on port 8766 with a scratch ideas store. Chrome ran at 320, 390 and 1440 px, with no horizontal overflow and the dropdown on screen at every width. At 1440 px, choosing ChatGPT GPT-6.2-Sol was kept after a reload, and Off then switched AI back off.

### Limitations

- **The worker does not use the setting yet.** The background worker is still not enabled, and its CLI stays code-only. When it is enabled, it should build its engine with `agent.make_engine(*ledger.engine_choice(db))`.
- **No real analysis has run through Codex.** Only the `{"ok": true}` probe has.
- **Skip link:** the "Skip to workspace" link shows over the activity bar in headless screenshots. This happened before this change too, and has not been looked into.

## Phase 3b: the Claude Code engine and one real run (4 December)

`git status` at the start showed `backend/app/ideas/agent.py` modified, with no other changes.

### Engine (`backend/app/ideas/agent.py`)

`ClaudeCodeEngine` runs `claude -p` (Claude Code 2.1.334) headless under the owner's claude.ai subscription. `claude auth status` reports `authMethod: claude.ai`.

The command is `claude -p --output-format json --max-turns 1 --tools "" --strict-mcp-config --mcp-config '{"mcpServers":{}}' --setting-sources "" --disable-slash-commands --no-session-persistence --system-prompt <protocol>`. It is run from an empty temporary folder, and the JSON request is sent on stdin.

- **Tools:** the model gets no built-in tools: no shell, no files and no web, so it has no network access through Claude Code and no way to place orders. It also gets no MCP servers and no user settings.
- **Research tools:** the six read-only research tools from section 4 run in `analyse()`, outside the model, under the existing protocol (at most 8 calls, 3 minutes).
- **Environment:** the engine passes only `HOME`, `PATH`, `TMPDIR`, `LANG`, `USER` and `LOGNAME`. `ANTHROPIC_API_KEY` is never passed on.
- **Login:** `--bare` was not used, because it ignores the subscription login. Without `USER`/`LOGNAME`, the CLI answered "Not logged in".
- **`--max-turns`:** accepted although `claude --help` does not list it.
- **Errors:** an engine error, timeout (150 s) or non-JSON reply counts as an invalid answer. Such an answer is retried once and then stored as `analysis_failed`.
- **Output:** code fences around the answer are stripped. The answer is validated against the section 4 schema, and the hard rules then apply.
- **Swapping engines:** `make_engine(name)` is the one place an engine is chosen. A Codex/ChatGPT engine only needs the same `engine(request) -> str` call and an entry in `ENGINES`. No Codex engine is written yet.

### Consent

`POST /api/ideas/settings` sets `ai_enabled`. It is off by default, local only, and accepts booleans only. The worker already calls the engine only when this is on. The worker CLI remains code-only, and the background worker is **not** enabled.

### Checks

Each check was run once:

| Command | Result |
|---|---|
| `.venv/bin/python -m unittest discover -s backend/tests -q` | 322 tests, OK |
| `npm --prefix frontend test` | 10 files, 68 tests passed |
| `npm --prefix frontend run build` | built |

The new tests inject a fake subprocess runner. They check:

- the command flags;
- that the API key is dropped;
- fence stripping;
- retry after an engine error, then failure after a timeout plus a non-JSON reply;
- engine selection by name;
- the consent route: 422 on a non-boolean, on and off locally, 403 from a non-loopback host.

### One real run, at 10:25 IST on 4 December

The run used a scratch store, `scratchpad/ideas-realrun.sqlite3`. The real ideas store was not touched.

**What was run:** `worker.run_cycle` at 1 Dec 12:07 IST, against the saved 12:05 full scan, with AI on in the scratch store only and the ban list left unknown (no network).

**The candidate was forced.** No stock qualified that day. MAHABANK, the one Setup A outlier (+1.31 pp vs Nifty), was pushed through and marked `AUDIT_ONLY`: not a qualifying candidate, because daily ATR is unknown with only 2 saved sessions.

**Result:**

- one engine call, about 11 s, no tool requests;
- status `ok`; the answer passed validation;
- verdict `no_trade`, with confidence `low`, and nothing was recorded as an idea.

**The model's stated reasons:**

- ATR is unknown;
- 1.31 pp is below the 2 pp minimum;
- sector checks are unknown;
- news coverage is insufficient;
- the ban list is unknown;
- the price was at the session high with RSI rising, so there was no exhaustion.

**The pack:** it held derived fields only, each with a source and as-of time. It contained no candle rows.

### Limitations

- **Only one real call has been made.** Real latency, the retry path and tool use have not been seen against the live model.
- **Real data does not reach the engine yet.** Daily history holds only the 27 Nov to 1 Dec sessions, so ATR, trend and swing levels are unknown and no real candidate can qualify until about 51 sessions are saved.
- **Previous-week levels look wrong.** The pack showed `previous_week` high 97.19, below the previous day's high of 98.9. This looks like a partial-week artefact and has not been checked yet.
- **Engine metadata is not stored.** The model name, cost and turn count from the Claude Code envelope are not saved with the analysis.

## Phase 3a: AI trade ideas backend with a fake engine (4 December)

The new package `backend/app/ideas/` stays isolated. It reads the chart scan, the saved cash candles, the quarterly-brief notices and ex-dates read-only, and writes only `private-data/ideas/ideas.sqlite3` (WAL, mode 0600). No real AI call is made. The engine is one function, and the tests use `FakeEngine`, which returns fixed JSON. Background AI is off by default (`settings.ai_enabled`), and the worker calls an engine only when that setting is on and an engine is passed in. Changes outside the package: the router registration in `main.py`.

- **Modules.**
  - `candidates.py`: setups A, B and C.
  - `evidence.py`: the evidence pack, built from pure functions.
  - `fingerprint.py`: the section 6 cache rules.
  - `agent.py`: the engine boundary, schema validation with one retry, and the hard rules.
  - `tools.py`: six read-only tools.
  - `ledger.py`: the store, grading and scorecard.
  - `worker.py`: one cycle.
  - `routes.py`: `GET /api/ideas` and `/api/ideas/ledger`.
  - `playbook.md`: section 5, verbatim, as `playbook-v1`.
- **Integrity rules in code.**
  - A check the stored data cannot make is listed in `unknown_checks`. It never counts as met, and it caps confidence at medium.
  - Candles count only if they ended by the scan's bar cutoff and were available by its as-of time.
  - Daily features exclude the current session and are cached once per stock per session in `static_daily`.
  - Ideas are immutable (SQLite triggers), cannot be recorded before their data cutoff, and are graded only on bars that start after they were recorded.
  - Reward-to-risk is recomputed in code from the middle of the entry zone. The engine's claimed value is ignored.
  - An unreadable F&O ban list blocks the idea.
- **Interpretations to confirm.**
  - "≥ 2 points against Nifty" (setup A) is read as ≥ 2 percentage points of excess return in the scan's 30-minute window.
  - Volume against the 20-day average is a proxy: cumulative volume against the average scaled by elapsed bars. No same-time-of-day history is stored.
  - The schema adds `time_stop_sessions` (an integer) so the time stop can be graded, and `no_trade_reason`.
  - The rule-only comparison enters at the first bar's open after recording and exits at the setup's time-stop close. The opposite direction is its negative minus cost, and no trade is 0.
- **Known gaps.**
  - No dated sector classification exists in the repository, so sector-peer and sector-wide checks are always unknown.
  - Setup B's surprise direction is unknown, because year-on-year profit and revenue are not stored.
  - Nifty's move since the previous close is not stored (setup C).
  - **No daily-candle history exists.** Daily features come from complete saved five-minute sessions, and the store has only three (27 Nov, 30 Nov, 1 Dec). ATR needs 15 sessions and the trend needs 51, so no live candidate can qualify until a daily source is added: Kite daily candles from the signed-in collector, or NSE's public history. That is needed before Phase 3b's real run.
- **Commands run.**
  - `.venv/bin/python -m unittest discover -s backend/tests -q`: **318 passed**, of which 51 are new across the six `test_ideas_*.py` files, on synthetic data labelled fictional.
  - `.venv/bin/python -W error::ResourceWarning -m unittest backend.tests.test_ideas_worker`: passed.
  - `npm --prefix frontend test`: 68 passed, unchanged by this backend-only phase.
- **Dry run on real data.** One code-only cycle at 1 Dec 12:07 IST, run against the saved 12:05 full scan with a scratch store, no engine and the ban list marked unknown. It returned status `ok` and 0 candidates. Six stocks were considered and excluded: five setup C levels had an unknown daily trend, and one setup A outlier had an unknown daily ATR.
- **Not done in this phase:** the real engine, the consent switch route, the ideas tab and the live trial (Phases 3b to 5).

## Phase 2: one freshness standard on every live tab (4 December)

`backend/app/freshness.py` (`freshness-v1`) adds the same `freshness` block to `/api/workspace/charts`, `/relative-moves`, `/earnings`, `/alerts` and `/api/research/paper-tests`. It holds `state`, `data_cutoff`, `analysis_started`, `analysis_finished`, `next_expected`, `coverage` and `reason`. The block is built from data already stored and the existing worker markers, so it makes no exchange, broker or model requests. A pinned `as_of` capture returns `freshness: null`.

- **States.** Intraday tabs (chart shortlist, live moves, paper tests) become stale more than 12 minutes after the data cutoff and fail when the worker reports `error` or fewer than 80% of stocks were priced. Priced means any status except `cycle_deadline`, `price_request_failed` and `missing_current_bars`, so the indicator warm-up does not count as a failure. Alerts follow the scanner and say "Scanner alerts paused" when it is failed, stale or not started. The quarterly brief becomes stale after 07:30 if today's 06:00 run has not completed, and fails when every source failed.
- **Calendar.** Trading days come from the NSE 2026 holiday circular (NSE/CMTR/71775), read from the locally cached PDF (SHA-256 `aa97e0af…dcacb`). It confirms that 10 Nov (Diwali-Balipratipada) and 24 Nov (Guru Nanak Jayanti) were trading holidays. The next holiday is 25 Dec. No 2027 list is loaded, so for 2027 weekdays are assumed to be trading days and the reason says so.
- **UI.** The new `Freshness` component (with its own CSS module) sits at the top of each live tab. It shows "Based on data up to HH:MM", the analysis time, the next update and an "x min old" counter that refreshes every 30 s. Intraday tabs turn amber on the client when the stale threshold passes between polls. While a new run is in progress, the previous results stay visible under "Updating… (started HH:MM). Showing results from HH:MM." Strategy research (except Paper tests) and Historical replay show "Historical study · frozen dataset". On those views the activity bar stops showing the live chart-scan status. A chart scan with under 80% coverage reads "Scan failed: N of T stocks priced at HH:MM", never "No stocks could be screened".
- **Commands run.**
  - `.venv/bin/python -m unittest discover -s backend/tests -q`: **267 passed** (17 new in `test_freshness.py`, built on the 1 Dec and 3 Dec records).
  - `npm --prefix frontend test`: **68 passed** (14 new).
  - `npm --prefix frontend run build`: passed.
- **Browser check.** A Playwright script in Chrome loaded every desk tab, Paper tests, Strategy research and `/history` at 320, 390 and 1440 px. It ran against a separate server on port 8765 reading the real private data. All 21 combinations showed the freshness block or the frozen note, with no console errors and no horizontal overflow. The live tabs showed "Not started" with the 1 Dec 15:10 scan at 0 of 218 priced. The quarterly brief was "Current".
- **Not run.** The Playwright replay suite (`npm --prefix frontend run test:browser`) needs port 8000, which the owner's running desk server held, and the server was left running. That server still runs the pre-change code until it is restarted.
- **Environment.** `.venv` and `frontend/node_modules` were deleted for a repository archive and rebuilt with Homebrew Python 3.14.6 and Node 25.9.0. Node 25 is outside `package.json` engines, but `npm ci` succeeded. Starlette's `httpx` deprecation warning remains. The launchd quarterly brief runs `.venv/bin/python`, so it could not have run while `.venv` was missing. Its saved run today is at 09:42:53.
- **Still open from Phase 1.**
  - The 1 Dec afternoon failure happened because the Mac slept with the lid closed. The `pmset` sleep/wake log matches every failed scan timestamp to within a second.
  - Catch-up to the latest bar, retries within a cycle, the RSS-note change, the 06:00 retries and the missing-observation reasons for paper tests are not done yet.


## Visible refresh and collection status on 1 December

The desktop and mobile desk now keep a status bar at the top throughout navigation. The bar distinguishes the selected view's request from a worker's analysis. The Activity button shows all four workers, their last recorded timestamps, and a next check when the worker reports one. A failed refresh preserves the user's current chart and marks it as previously loaded. A change of stock, time or study requires data for the new selection.

- `.venv/bin/python -m unittest discover -s backend/tests -q` passed 250 tests. Fixture validation and `.venv/bin/python -m pip check` passed. Tests covered worker interruption and concurrency, partial publication, an older collector, and read-only or inaccessible status storage.
- `npm --prefix frontend test` passed 54 tests. `npm --prefix frontend run build` passed type checking and built 70 modules. The eight Playwright replay checks passed in an isolated copy using separate loopback ports. A Chrome check against the compiled desk delayed a refresh, simulated a failure and retried successfully. The expanded source list remained open and its visible position stayed anchored. The desktop and both mobile layouts kept the indicator pinned.
- Verified `/api/workspace/activity` on the normal local dashboard. Today's collector was already running before the update. Its held lock and saved publications are visible. Detailed in-progress phases become available with the next normal collector start. The 15:30 IST deadline still governs collection.

## Automatic collection stops at 15:30 IST

The installed Mac schedule now runs the quarterly brief once daily at 06:00 IST. At 15:47 on 30 November the live collectors had already exited. Ran `.venv/bin/python scripts/install_morning_brief.py install` and verified with `status` that launchd had one trigger at 06:00 and the job was idle. The desk's saved views remain available after the cutoff. On days when the market session ends at 15:30, the bar first available after that deadline is outside automatic collection.

The scanner, news and paper workers and earnings collector enforce the deadline. A test process blocked in a sleep exited at its shortened deadline. The actual after-hours earnings and scanner CLIs exited before contacting their sources. The local dashboard returned HTTP 200 after its server reload. `.venv/bin/python -m unittest discover -s backend/tests -q` passed 239 tests. Fixture validation and `.venv/bin/python -m pip check` passed. `npm --prefix frontend test` passed 47 tests and `npm --prefix frontend run build` passed.

## Quarterly-results coverage on 30 November

The 14:58 IST brief found zero confirmed quarterly meetings or releases for 30 November through 1 December among 218 listed-options stocks. The date-filtered NSE equity calendar returned ten meeting entries. One matched the roster. POWERGRID's meeting intimation lists fundraising as its agenda. The brief also read 23 dated reports. Two of the four rolling feeds passed every check, and the dated roster came from 27 November. The status remains partial. [NSE calendar for the dates](https://www.nseindia.in/api/event-calendar?from_date=30-11-2026&to_date=01-12-2026) · [POWERGRID filing](https://nsearchives.nseindia.in/corporate/ixbrl/PRIOR_INTIMATION_2660_20261126_192925557_WEB.html)

- Ran the public-source collector via `backend.app.exchange_brief.collect()` and verified the saved `nse-quarterly-brief-v2` response at `GET /api/workspace/earnings`. The dashboard distinguishes an empty search from a partial, unavailable, stale or uncollected brief. It displays the calendar check and flags eligible meetings with an unclear results purpose for filing review.
- `.venv/bin/python -m unittest discover -s backend/tests -q` passed 230 tests. The synthetic fixture validator and `.venv/bin/python -m pip check` passed. `npm --prefix frontend test` passed 46 tests. `npm --prefix frontend run build` passed TypeScript checks and the production build. Chrome displayed the actual calendar counts and the source link at 1280, 390 and 320 pixels. No horizontal overflow or JavaScript errors were observed in these checks.

## GitHub release verification on 30 November

- `.venv/bin/python -m unittest discover -s backend/tests -q` passed all 227 tests in the workspace and again in a temporary checkout containing only files staged for Git. `.venv/bin/python -m backend.app.validate` verified 6 synthetic instruments, 27 bars, 5 eligibility records and 2 evidence records in both environments. The backend test run emitted the existing Starlette deprecation warning.
- `npm --prefix frontend test` passed all 38 tests. `npm --prefix frontend run build` passed TypeScript checks and built 65 modules. `.venv/bin/python -m pip check` and `git diff --cached --check` both passed. The browser suite was skipped in this release check because its test server needs the running desk's port.
- The repository includes the strategy rules, aggregate comparisons, and public filing references. Original research notes with individual price observations are retained under the ignored `private-data/release-notes/` directory on the owner's Mac.
- The 30 November attempt to publish `3eabcdf` with `git push origin main` returned HTTP 403. GitHub reported read access for the active account and no pending invitation to this repository. At that check `git ls-remote origin refs/heads/main` still returned `a407e04`.
- The retry of `git push origin main` published all four pending commits. `git ls-remote origin refs/heads/main` confirmed GitHub had advanced to `b9c8ff9`.

## Local paper testing from 30 November, 12:56 IST

The new **Strategy research → Paper tests** panel reports hypothetical cash-stock outcomes for two existing shortlists. It compares following and fading a Nifty-relative outlier, fading only outliers with routine or unmatched news, the support/resistance direction and its opposite. It also shows the flat baseline, original news coverage, denominators, missed windows and both cost assumptions. [Live paper dashboard](http://127.0.0.1:8000/desk#strategies/paper) · [Frozen protocol and first results](../strategies/PAPER_TESTS.md)

- Registered `live-cash-paper-v1` at 12:56:42.197028 IST. The SQLite protocol SHA-256 is `63efbeaae65f037de4eda280a05717c53b2d5ff9b9cc3dd25cd6d8df28ab90d3`. The session worker reads the local Kite and earnings stores and writes `private-data/strategies/paper-tests.sqlite3`. Today's existing broker, news and price reassessment processes continued running. The normal full-universe watch command starts the local paper worker on subsequent sessions.
- At 12:59:42, the retrospective ledger contained 95 first observations across the two families with 81 scored and 14 pending. The unconditional fade averaged +0.012% after a hypothetical five-basis-point round trip across 35 outliers and −0.038% after ten. The news-conditioned fade took 27 of the 35 opportunities and averaged −0.049% at five basis points including the eight flat observations. The level direction averaged −0.002% over 46 opportunities at five basis points. Three further signals were prospectively recorded for 13:00 entry with outcomes pending. Symbol repeats within a method family and session are suppressed.
- An independent reconstruction from the local cash bars reproduced all 81 entry prices, exit prices, directions and five net means. The Bosch example preserved the original news assessment and excluded a filing discovered after the signal.
- Re-ran `.venv/bin/python private-data/shortlist-january/verify_methods.py private-data/shortlist-january` and the same verifier with `private-data/shortlist-march`. Both independently reproduced ranks and results for each date in the two existing studies (126 and 162 scans). The historical sample covers 32 sessions. The new news test has one session to date, and option contract returns remain unmeasured.
- `.venv/bin/python -m unittest discover -s backend/tests -q` passed 227 tests. `npm --prefix frontend test` passed 38 tests and `npm --prefix frontend run build` passed. The fixture validator, pip dependency check and `git diff --check` passed. Production Chrome at 1,280, 390 and 320 px loaded the real API, displayed the distinct cohorts, selected the news-conditioned fade, and refreshed without page errors, external requests or horizontal overflow.

## Live moves and news annotations on 30 November

The daily desk has a **Live moves & news** tab. It opens the latest Nifty-relative movers first and shows the news note directly under each stock. Every price-selected row stays in its original order, including rising and falling stocks with no matching news. Select **Inspect [symbol] chart** to examine the price action or **Sources and timing** to see what the desk knew at the original scan and what it learned later. [Open the dashboard on this Mac](http://127.0.0.1:8000/desk#moves)

- Rule `market-move-catalyst-v3` describes the possible business significance of a release, company development or routine announcement. When a usable company news or filing check yields no timely match, the note gives the search result and coverage. Unavailable checks and conflicting reports have separate labels. The price-rise highlight uses the underlying stock’s 30-minute return. Attribution and the fair size of a market reaction remain unknown.
- The production scan ending at 11:10 IST showed five market movers. All five remained visible when the checked sources returned no matching news. An earlier saved example showed how a later review can attach an individually verified investor-meeting notice and retain the original coverage. [Open the saved example](http://127.0.0.1:8000/desk?capture_at=2026-11-30T10%3A02%3A56.647979%2B05%3A30&review_at=2026-11-30T10%3A09%3A12%2B05%3A30#moves)
- `.venv/bin/python -m unittest discover -s backend/tests -q` passed 211 tests. `npm --prefix frontend test` passed 36 tests and `npm --prefix frontend run build` passed. `git diff --check` passed. Chrome on the production loopback server verified the direct link and row counts at 1,280, 390 and 320 px. Opening the pinned chart preserved all five rows. The news labels and issuer filing link were visible, with zero browser errors and no horizontal overflow. The authenticated price collector remained running. At 11:14 the local earnings SQLite held 58 stock observations under v3.

## Live review of news around a price move on 30 November

The live Chart shortlist and Strategy research → Relative moves now show what was known at a price observation, what appeared during the 30-minute window and what the desk discovered later. The filter can select a concrete event, general context, an unusually large move with only general context, or an inconclusive search. It operates on the displayed shortlists. The independent stock and Nifty windows use seven completed five-minute closes. The fundamental impact of an event, sector causes and the probability of reversal remain unmeasured. [Decision criteria and limitations](../strategies/STRATEGY_STATUS.md#checking-a-possible-catalyst-for-a-live-move)

- The authenticated broker scanner and its local price reassessment continued running. A separate free public-source worker started on the Mac for this session. Future `python -m backend.app.kite_capture --universe --watch` sessions start it automatically. Four publisher/exchange RSS endpoints have a 15-minute per-source refresh interval. The worker also records decisions between refreshes as new price observations arrive. Page requests read SQLite. No model service or extra Kite candle requests enter the news path. [NSE feeds](https://www.nseindia.com/static/rss-feed) · [NDTV.com RSS](https://www.ndtv.com/rss) · [Akashvani business news](https://newsonair.gov.in/category/business/)
- The 10:09 IST source capture saw 221 NSE announcements, 20 integrated financial filings, 20 NDTV business items and 10 Akashvani business items. Two announcements were matched to Axis Bank, and one integrated filing to Siemens Energy India. Neither publisher snapshot yielded an unambiguous single-company headline for an eligible issuer under the current matching rule. These counts describe the retrieved items. The rolling feeds did not span the entire 72-hour lookback for all sources.
- Verified PI Industries on the corrected 10:00 candle, first received at 10:02:52.692388 and published under the corrected scan at 10:02:56.647979. Original coverage was unavailable. A Friday company filing on December investor meetings was individually checked at 10:08:07.140718. Its publication time was corroborated to the minute, and the comparison uses the end of that minute. The 10:09:12 review under `market-move-catalyst-v2` flagged PI Industries for review with incomplete history. One of the five displayed market outliers met that filter. [Open the pinned observation on this Mac](http://127.0.0.1:8000/desk?capture_at=2026-11-30T10%3A02%3A56.647979%2B05%3A30&review_at=2026-11-30T10%3A09%3A12%2B05%3A30#strategies/relative) · [Company filing](https://nsearchives.nseindia.com/corporate/PIIND_27112026165513_Intimation-_Investor_call_26112026.pdf) · [Publication minute](https://earningscanvas.in/announcements?id=nse-106872876)
- The existing private earnings database at `private-data/earnings/brief.sqlite3` now holds dated issuer mappings, source checks, versioned headlines, original decisions and subsequent findings. Price snapshots stay in `private-data/kite/cash-candles.sqlite`. The 10:13 IST local read showed 25 v2 stock observations through the 10:10 candle and three saved later-review rows. Original decisions are keyed by scan, symbol and rule version. The later ledger adds its review cutoff. The original receipt remains the cutoff on corrected price scans.
- `.venv/bin/python -m unittest discover -s backend/tests -q` passed 206 tests. `npm --prefix frontend test` passed 31 tests. `npm --prefix frontend run build`, `.venv/bin/python -m pip check`, `.venv/bin/python -m backend.app.validate` and `git diff --check` passed. The production HTTP endpoints returned the expected original and fixed later verdict and rejected a future cutoff and a reversed review time with 422. Chrome at 1,280 px and 390 px verified that the later tentative filter selects only PI Industries, the filing links and publication precision render, and its chart opens without browser errors or horizontal overflow.

## Market-open check on 30 November

The NSE capital-market status was open at 09:31 IST, observed on the Mac at 09:33:02. The saved 09:31:57 earnings brief found zero confirmed quarterly events for 30 November through 1 December across 218 names in the 27 November options contract file. Four rolling feeds and 23 dated reports contributed. The current-day membership file was unavailable. The archived report gaps on 10 and 24 November coincide with NSE holidays. [Exchange status](https://www.nseindia.in/api/marketStatus) · [Exchange holiday circular](https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf)

The local server returned waiting states for `/api/workspace/charts` and `/api/workspace/relative-moves`. A single local POST to `/api/workspace/start-scanner` opened the watch collector in Terminal and `lsof` confirmed it held the private collector lock. At the 09:33 check, the Kite database had no saved candle scan for the session. The watch collector requires the owner's Terminal prompts and browser sign-in. With complete session data the first possible 30-minute close-to-close comparison ends at 09:50 IST and the level ranking first has 20 completed bars at 10:55 IST.

Kite recorded 218 confirmed stock-option underlyings at 09:33:58. A read-only reconciliation of the 1,828 notices already saved by the morning brief against those symbols also returned zero confirmed in-window events. The brief had originally filtered rolling feeds using the earlier roster. The 09:35 cash-price round, saved at 09:36:31, covered all 218 symbols. TECHM had a known ex-date. A one-off check ranked the remaining opening moves by absolute size. This early comparison used only cash candles available at the scan time. The private report `private-data/session-observations/2026-11-30T0935-IST-opening-movers.json` retains both prices, coverage, receipts and source identifiers.

The original 09:30 round returned 72 Friday stock bars ending at 15:15 for each of the 166 names reached before its deadline. The old rule required 75 bars for both the stocks and Nifty. It therefore withheld every stock level in the 09:35 round. Requesting Friday and Monday in separate, rate-limited calls produced the same Friday cutoff. This ruled out the initial explanation that the combined request had truncated Friday. NSE's closing-auction regime ended continuous trading at 15:15 for applicable cash stocks on both dates. Nifty's index feed had 75 bars through 15:30. From 7 December the exchange's revised regime restores the 15:30 continuous close. [NSE closing-auction FAQ](https://nsearchives.nseindia.com/web/mediaattachment/2026-10/FAQs_on_Closing_Auction_Session_CAS_in_the_CM_and_changes_in_FO_Segment_ver3_20261023220345.pdf) · [Revised timetable](https://nsearchives.nseindia.com/web/mediaattachment/2026-11/FAQs_for_CM_and_FO_FOR_CAS_2.0_20261109152618.pdf)

An authenticated operator handoff verified the new process's data access before releasing the old collector. The new process recorded the current universe at 09:37:53. The split-request change stores each response's actual receipt and caches a complete prior for later cycles. The frontend distinguishes an indicator warm-up, missing usable coverage and a completed screen with no candidates. Before the exchange-calendar correction, 160 backend tests and 26 frontend tests passed, and the production frontend build and Git whitespace checks passed.

The dated [NSE cash security master](https://nsearchives.nseindia.com/content/cm/NSE_CM_security_27112026.csv.gz), observed at 09:42:35 IST, explicitly flags all 218 current stocks for Friday's closing auction. Friday's [derivatives file](https://nsearchives.nseindia.com/content/fo/NSE_FO_contract_27112026.csv.gz) and today's saved Kite membership agree symbol for symbol. Monday's cash master was unavailable at the check, so Monday's current universe comes from Kite and its per-stock exchange auction flags remain unverified. The private reconciliation and dated source hashes live in `private-data/kite/cas/2026-11-27/`.

The v2 rule accepts a complete dated continuous session for each stock. Positive prior auction eligibility gets the 15:15 close, explicitly ineligible stocks retain the 15:30 close, and missing evidence withholds the level. The regular full-universe collector uses the current derivatives roster for same-day session timing. Live timeframe aggregates respect dated continuous hours and withhold an interval that needs unknown hours. The Nifty prior-session check still needs 75 bars. Later legacy auction cutoffs cannot displace the final continuous-session snapshot.

The authorized market-data process stays in its Terminal. A session-bounded `.venv/bin/python -m backend.app.live_session_recheck --session 2026-11-30 --watch` reads each fully attempted legacy round from the local SQLite database and publishes the corrected rule with the real reassessment time. Its own operation makes zero broker or exchange calls. The 09:40 cutoff, received at 09:42:52, was reassessed at 09:44:13. At that time the chart API showed 217 stocks warming up and TECHM excluded. All three 09:35 opening movers remained above Friday's continuous-session highs at 09:40. The independent follow-up in `private-data/session-observations/2026-11-30T0940-IST-opening-followup.json` retains original and follow-up clocks, levels and the master hash. These opening moves were a descriptive observation across underlying stocks.

The next automatic scan reached all 218 again. The 09:45 cutoff was received at 09:47:53 and reassessed at 09:47:57 with 217 warming up and one ex-date. Today's authenticated process still requests both Friday and current prices while the local recheck uses its saved receipts. A newly started v2 collector can reuse its verified Friday levels and then request only the current stock session. The full backend suite passed 171 tests, the frontend passed 26 tests, the production build passed and `git diff --check` was clean.

The first full 30-minute comparison used the 09:20 and 09:50 closes. The raw capture and v2 publication both completed at 09:52:54 IST. The rule identified 28 of 217 measured stocks with a move at least one percentage point away from Nifty 50. An independent check reconstructed all 217 changes from seven consecutive timestamped closes and the Nifty reference, then matched the five displayed symbols and unrounded differences. The private observation is `private-data/session-observations/2026-11-30T0950-IST-market-relative.json`. Production Chrome displayed all five and opened the leading stock’s chart. The level-filtered shortlist was still warming up.

## Historical quarterly results and price reactions

The Quarterly results tab now displays a locally saved study of HDFC Bank, Infosys and TCS. The fixed roster covers eight fiscal quarters each. All 24 original filings have verified NSE timestamps, document hashes, and a reviewed consolidated profit figure with its year-ago comparator. Five HDFC Bank profit comparisons carry merger or investment-accounting cautions and were excluded from the growth groups. No pre-release consensus dataset was used. [Shareable study](../strategies/EARNINGS_REACTIONS.md) · [Protocol and rerun commands](EARNINGS_REACTION.md) · [Local storage map](../data/README.md#private-local-storage)

- The market bundle contains 2,080 daily OHLC records spanning 520 scheduled cash sessions for each of the three stocks and the Nifty 50. It includes 17 corporate actions, five special sessions and confirmations of listed stock options before all 24 filings. NSE release timestamps and modeled end-of-day archive availability are separate from the actual capture timestamps. All of the underlying source material lives under the ignored `private-data/earnings-reaction/` directory.
- First closes were measurable for 23 releases. Eighteen crossed an absolute one-percentage-point excess over Nifty by the first close and four more by the second. One path stopped at a special session before crossing. One in-session release requires intraday data. Eleven paths reached session ten, twelve had partial results and one was unscored. The study covers underlying prices and includes the overnight move.
- `.venv/bin/python -m backend.app.earnings_release_sources` returned 24 filings and 24 reviewed facts with zero HTTP requests on replay. `.venv/bin/python -m backend.app.earnings_price_sources --offline` reproduced all 2,080 prices and 24 confirmations with zero HTTP requests. Repeating `.venv/bin/python -m backend.app.earnings_reaction_store` returned a cache hit for study `59d6a7242b32dfbc4148a00933ff70bf26e77fd34ed0b54505ff8dc64c1fef5a` and left one study and 24 outcomes in the existing earnings SQLite database. The morning-brief tables still contained 23 daily reports, 1,828 notices and five saved brief runs at verification time.
- `.venv/bin/python private-data/earnings-reaction/verify_saved_study.py` independently reconstructed 164 usable stock and benchmark closing horizons from original price responses, verified all 24 exchange dissemination timestamps, both filing hashes per quarter, 94 market source digests, timing, first-session summaries and profit-group direction counts. SQLite integrity and foreign-key checks passed. A second-source check of the two sessions around one result per company matched all 48 stock and index OHLC values in the official daily equity and index files. The private cross-check is in `private-data/earnings-reaction/price-crosscheck/audit.json`.
- `.venv/bin/python -m unittest discover -s backend/tests -q` passed 158 tests with the existing Starlette deprecation warning. Frontend `npm test` passed 21 tests and `npm run build` passed typecheck and production bundling. Chrome opened the saved study on the production local server at widths of 320, 390 and 1,440 pixels. At each width the panel made one local study request and zero external requests, displayed the actual Infosys return and profit and the HDFC Bank comparability note, and passed the checked accessibility and overflow assertions.

## New tests of proximity, one-hour confirmation and opening-range continuation

Two previously unscored 2026 periods were fixed before looking at their outcomes. The study kept the twelve-name roster and existing level ranking. At nine non-overlapping observation windows per regular session it measured direction over 30 minutes with a candle for manual review, compared the approaching and similarly near stocks, and tested two alternatives. The [protocol](METHODS_TRIAL.md) records the definitions and decision thresholds. The [shareable results](../strategies/HISTORICAL_METHODS.md) include sample sizes, raw direction counts, session-weighted percentages, costs, sensitivity, and the inputs still needed for fundamentals and options returns. The Overall tab shows these results on demand.

- January contained 14 sessions and 126 scans, with 11 of 12 price checks passing. ITC failed the 2 January price check. TCS was excluded on its known 16 January ex-date. March contained 18 sessions and 162 scans, with 12 of 12 stocks passing the 27 February check. Two official corporate-action sources agreed. One independent minute-to-five-minute reconstruction matched 30,600 complete bars from 153,000 source minutes, including reference days. [January NSE price check](https://archives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_20260102_F_0000.csv.zip) · [March NSE price check](https://archives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_20260227_F_0000.csv.zip)
- Both period ledgers were stored and checked for as-of boundaries, eligibility, matching and absence of forward outcomes before either scoring run. The blind SHA-256 hashes were `6717e844cd547d9c1c70d39ba3c2a4ff28cb93ed9fb5ce2029b0a66add3fe103` and `bd308df68e1b28e8a8b46af991b0d01d12528ecc244ad2cc7a67b1033b521c04`. Rerunning `.venv/bin/python -m backend.app.methods_holdout freeze` then `.venv/bin/python -m backend.app.methods_holdout score` reproduced both ledgers and both reports byte-for-byte. Source and result files live in the ignored `private-data/shortlist-january/` and `private-data/shortlist-march/` directories.
- The matched revisit differences were +6.04 and +10.00 percentage points across 38 and 23 pairs, respectively. Both periods met the ten-contributing-session and positive-difference threshold for a forward alert study. January's leave-one-session-out difference reached −0.86 points. All three directional rules had negative average stock moves after the hypothetical five-basis-point round trip in both months. No live rule or alert threshold changed.
- The independent private verifier rebuilt the four pick lists and all reported period and daily measures from cash prices. Both `.venv/bin/python private-data/shortlist-january/verify_methods.py private-data/shortlist-january` and the same command with `private-data/shortlist-march` as the argument passed. The checker covered directions, controls, revisit outcomes, counts, weighting, overlap and cost scenarios. No broker, model or paid data requests were required for this study.
- `.venv/bin/python -m unittest discover -s backend/tests -q` passed 136 tests with the existing Starlette deprecation warning. Frontend Vitest passed 19 tests, typecheck and production build passed, and the fixture validator, pip check and Git whitespace check passed. The production HTTP route matched both saved reports. Chrome at 320, 390 and 1,440 px verified that the panel loads on demand and renders all four methods. The checked panel had no browser errors, horizontal overflow or automated WCAG A/AA findings.

## Shareable application and strategy handoff

The [application overview](../strategies/README.md) describes the user's day, the evidence available in each tab and the work still awaiting live verification. The [strategy status](../strategies/STRATEGY_STATUS.md) records the active thresholds, archive and live benchmarks, alert behavior, study denominators and historical baselines. Its final section gives a new researcher a copy-ready prompt and identifies previously examined dates.

For this documentation update, read-only checks of `/api/workspace/charts`, `/api/workspace/earnings` and `/api/research/shortlist-tests` confirmed the waiting scanner, partial brief and both saved holdouts. An inline `.venv/bin/python` check compared the aggregate figures with both private JSON reports, including 229 paired scans, 466 selected and 2,117 comparison chart appearances. The Markdown link check resolved all 22 local destinations and anchors in the two files. The three public data-source links responded successfully. `git diff --check` passed. No new market study or application test suite was run for these documentation edits.

## Shortlist tests on new dates

The twelve November names were carried unchanged into 1–24 December 2025 and 9–27 February 2026. Both protocols and both full blind ledgers were fixed before scoring either period. The Overall tab now displays the saved comparisons. Live alerts still use the existing approach-zone rule. [December protocol](SHORTLIST_TEST.md) · [February replication](SHORTLIST_REPLICATION.md)

| Equal-session-weight evidence | December | February |
| --- | ---: | ---: |
| Sessions / price-checked stocks | 18 / 11 of 12 | 15 / 12 of 12 |
| Scheduled non-overlapping observations | 162 | 135 |
| Scans with a level shortlist / complete matched comparison | 127 / 126 | 103 / 103 |
| Scored shortlisted chart observations / other chart observations | 251 / 1,096 | 215 / 1,021 |
| Charts revisiting their preselected level, shortlisted / other | 34.94% / 16.01% | 38.55% / 13.06% |
| Revisit difference, percentage points | +18.93 | +25.49 |
| Sessions with a positive revisit difference | 17 of 18 | 14 of 15 |
| Revisit difference omitting one session, min to max | +17.50 to +20.33 pp | +22.12 to +28.16 pp |
| Signed underlying move vs direction-matched controls | +0.0225 pp | −0.0343 pp |
| Indicator tie-breakers changed first pick / top-five membership | 4 / 0 scans | 9 / 0 scans |
| Five-minute scans / combined relative setups | 1,008 / 0 | 840 / 0 |

The level shortlist concentrated attention on stocks that went on to trade at their watched price. The screen explicitly selects stocks already close to their level. This design cannot isolate the additional value of an approach over proximity alone. The direction-matched cash effect changed sign across periods. Bollinger Band and RSI ranking produced virtually the same review lists as exact distance. On the scans where first place changed, the indicator-ranked pick had one fewer raw visit than the distance pick in each period. The other stocks are contemporaneous alternatives across this selected, bank-heavy cohort. Industry-specific effects, full-universe results, human time saved and option profitability remain unmeasured.

At full five-minute cadence the desk saw standalone peer outliers on three stock-days in December and seven in February. Neither period produced a qualifying peer-plus-level approach. Consecutive level-shortlist appearances repeated the same stock 532 and 538 times respectively. These counts describe chart appearances. They do not count delivered alerts, which use separate zone-entry state.

Minute-level inputs were reaggregated independently and matched all 17,086 December and 14,400 February five-minute candles including reference sessions. The pre-period NSE price check excluded December ITC. Dated prior-session derivatives archives verified membership. HINDUNILVR's documented 5 December special session and the following prior-level reference on 8 December were excluded. Partial or late candles remained subject to the usual availability and continuity checks. December had one unscored primary pair. Archive receipt times are modeled and the minute archive's upstream adjustment policy is unknown. [Pinned archive](https://huggingface.co/datasets/BharathPESU/nifty50-1min-data/tree/fdad5c0686232eb49cf3f0036c575f67630bf744) · [NSE November price check](https://archives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_20251128_F_0000.csv.zip) · [NSE February price check](https://archives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_20260206_F_0000.csv.zip) · [Exchange notice](https://nsearchives.nseindia.com/content/circulars/FAOP71627.pdf)

From the workspace run the following with the corresponding private source files present. Freeze writes only the observed charts and targets. Score verifies that the existing ledger and inputs match before reading outcome windows. Both stages preserve existing files on a conflicting replay.

```sh
.venv/bin/python -m backend.app.shortlist_holdout freeze --period december
.venv/bin/python -m backend.app.shortlist_holdout freeze --period february
.venv/bin/python -m backend.app.shortlist_holdout score --period december
.venv/bin/python -m backend.app.shortlist_holdout score --period february
```

The blind SHA-256 digests were `796a1ae7d5f6668b360cdff29ad33bee1c019787396b9f833c77bb2ae1a28fd2` and `821d71af4be19f56265a088f0de4e50118d14821a499e920fc47bf2255a7c3bb`. The private independent `verify_holdout.py` and `check_report.py` calculations reproduced every day's visit and directional comparison, aggregate denominators, ranking changes, sensitivity and repeat counts in both periods. Original observations and scored ledgers are in the ignored `private-data/shortlist-december/` and `private-data/shortlist-february/` directories. No broker or model calls were made. Free historical inputs were downloaded from the public archives.

Verification for the two new tests included a byte-identical repeat of both freeze and score stages in each period. `.venv/bin/python -m unittest discover -s backend/tests -q` passed 128 tests with the existing Starlette deprecation warning. The fixture validator, `pip check`, and `git diff --check` passed. Frontend Vitest passed 18 tests and the typecheck and production build passed. The local HTTP endpoint matched both saved private reports. Chrome exercised both rules in the production Overall panel at 320, 390 and 1,440 px. There were no browser errors, horizontal overflow or automated WCAG A/AA findings in the tested panel.

## Local strategy tabs and comparable replay on 30 November 2026

The desk now has Strategy research views for Overall, Support & resistance, and Relative moves. The user can step through scans chronologically, jump to recorded candidate/outlier times when exploring the archive, inspect closed candles and explicitly reveal the delayed outcome. Overall compares the two methods at matching cutoff times and reports sample coverage. The full [comparison protocol](CHART_TRIAL.md#comparing-methods-at-five-minute-intervals) records the distinction between a raw outlier and a qualifying setup.

- Ran `.venv/bin/python -m backend.app.strategy_store` to populate both archived cohorts. The four-time schedule was retained while the same threshold was replayed every five minutes. In a subsequent evidence revision the independent outlier diagnostic was attached to blind scans. The scores, rankings and paired outcomes remained identical across the two five-minute revisions. A warm repeat reused both current runs in approximately 0.26 seconds. The private SQLite file on this host contains six retained versions across two cohorts, uses 30,507,008 bytes and has owner-only permissions. `PRAGMA integrity_check` returned ok, foreign-key checks found no violations, and `git check-ignore private-data/strategies/experiments.sqlite3` confirmed exclusion.
- Queried both actual comparison summaries. The fixed 10:55–15:30 candle cutoffs produced 392 October stops and 784 November stops. There were 716 nonempty level shortlists across 125 distinct first-pick stock/session pairs, 615 scorable picks and 272 level revisits. The ≥1 percentage point peer-relative approach screen produced no combined setups. Four raw outlier observations were from a single SBIN date. These selected, previously explored price archives contain no historical sector-index, comprehensive news or options fill evidence. Historical candlestick availability remains modeled.
- Verified all 1,176 five-minute scan and reveal responses and the 84 original four-stop observations against regenerated results before the standalone outlier diagnostic was added. Compared both five-minute versions’ scored records and independently inspected all four raw outlier timestamps in the final version. At 13:46 IST on 4 November 2025, the new on-demand chart endpoint returned 54 completed SBIN five-minute candles ending at 13:45 and the previous session’s high. It checks the selected run's actual archive hashes and excludes future candles. At that stop four intraday reference intervals were available, with week/month unknown. The monthly candle is unknown for all selections in the two short trial archives.
- The live collector computes the peer screen from the same cash candles it already read. It requests Nifty 50 at most once per eligible round for the independent market outlier list, then looks up already-saved dated quarterly notices locally. Missing market/filing context stays unknown. A synthetic full-round regression verified four stock requests and one shared index request and a flagged move outside the previous high with no reversal setup. Verified receipt-bounded versions, multi-session history/coverage guards and manual/outcome separation. Live market-hours latency and benchmark coverage still await an authenticated full-universe session.
- `.venv/bin/python -m unittest discover -s backend/tests -q` passed 115 tests, with the existing Starlette TestClient deprecation warning. `.venv/bin/python -m backend.app.validate`, `.venv/bin/python -m pip check`, `git diff --check` and the real proxy smoke test `.venv/bin/python scripts/check_http.py` passed. Frontend typecheck and production build passed with 57 modules, Vitest passed 17 tests and the existing Playwright regression suite passed 8. Chrome checks exercised study, cadence and method selection, blind/reveal boundaries, stock and outlier navigation, missing evidence and the market waiting state at 1440, 390 and 320 px. The production SBIN deep link and inspection button were verified in the owner's Chrome. Screenshots are in ignored `artifacts/strategies/`.
- No archive replay required a Kite request, ChatGPT call or cloud database. Fundamentals remain separate future research inputs. Publication/receipt timestamps and retained filing revisions are required before incorporating them into historical comparisons.

## Exploratory check of first failed breaks on 30 November

Two independent read-only Python calculations reproduced the counts and monthly stock moves below. Ran `.venv/bin/python -` from the repository root, using `backend.app.chart_trial.build_blind_trial`, `read_inputs` and `interval_bars` on the existing private October and November 2025 cohorts. The rule was specified before inspecting these results. The archive periods had already been used for earlier research.

For each eligible stock, session and side, inspect its first strict intrabar breach of the preceding regular session's high or low. Require the preceding close inside the prior range, using the opening price for the first bar. Classify the breach by whether that candle closed strictly inside the prior range or beyond the breached level. Ignore equal closes, candles breaching both sides and later attempts on the same side. Retain the trial's membership, price-quality, known ex-date, availability and regular-session checks. Skip one complete five-minute bar after the signal for manual review. Measure six contiguous same-session bars from their first open to last close, signing upward moves positively after a low breach and downward moves positively after a high breach.

| Period | First breach closed | Observations | Moved in reversal direction | Mean signed stock move | Median signed stock move |
| --- | --- | ---: | ---: | ---: | ---: |
| October | Inside | 11 | 5 | +0.0245% | −0.0305% |
| October | Outside | 7 | 5 | +0.1436% | +0.1106% |
| November | Inside | 61 | 26 | −0.0638% | −0.0524% |
| November | Outside | 44 | 30 | +0.0497% | +0.0769% |

Of the 72 closes back inside, 43 occurred on the opening candle. This was an exploratory measurement of subsequent underlying movement with reconstructed feed timing. It did not test unusually large moves relative to a sector index, the cause of any move, independently sampled events, contract prices, or trading costs.

## Daily research desk on 30 November 2026

The production UI is served by FastAPI at `http://127.0.0.1:8000/desk`. The Mac launcher is [Open Research Desk.command](../Open%20Research%20Desk.command). Open the earnings tab for the morning brief, chart shortlist for the Kite sign-in button and live coverage, or the alerts tab for saved watches and zone entries. The code uses stock underlyings exclusively and offers research controls only.

- Registered the local launchd job with `.venv/bin/python scripts/install_morning_brief.py install`. A second install preserved the same service. Verified `status` showed 06:00, 21:00 and 23:50 India local time. Triggered `run-now` through launchd and observed exit 0, a persisted dated brief and the actual capture timestamp. The first on-clock 06:00 run is still ahead as of this check. Keeping this Mac logged in, awake and online permits on-time collection.
- The initial local 30 November–1 December brief used the 27 November contract file, matched all 218 stock-option issuers, read 23 daily exchange reports in a 35-calendar-day lookback and checked four rolling feeds. It found zero confirmed quarterly events in that window. The 10 and 24 November weekday archives were absent, so the UI shows partial coverage. The live NSE parser also recovered announced quarterly meetings for LODHA, BHARTIARTL and TIINDIA from the official 27 October report in a separate dated check. That check retained today's actual observation time.
- The live collector builds a same-day Kite universe, requests completed five-minute equity candles, checks the previous regular session and corporate actions, then ranks by level distance, Bollinger and RSI. It persists all candidates, coverage, timing and changed OHLCV. Known ex-dates block structural ranking while fresh prices can still update manual alerts. Starting before 06:00 IST printed the trading-day sign-in instruction and exited before account access.
- Tested 250 fictional underlyings in a temporary scanner store, including 24,000 candle versions, five displayed candidates and 250 first-entry alerts. This checks software capacity. Full-universe coverage, first-bar latency and relevance to the owner still require an authenticated trading session. The 84 archived blind scan stops remain available during off hours.
- The official local Codex CLI reported a ChatGPT sign-in and returned a plain-language answer to the fixed ranking-rule prompt. The optional button checks the sign-in method, keeps private observations out of the prompt and caches a successful response in the server process. Routine scans and alerts make zero model calls.
- Ran `.venv/bin/python -m unittest discover -s backend/tests -q`, `.venv/bin/python -m backend.app.validate` and `.venv/bin/python -m pip check`. The full suite passed 93 tests, the bundled fixtures validated and the environment reported no broken requirements. The existing TestClient deprecation warning persists. `git diff --check` passed and `git check-ignore` confirmed the private earnings and chart stores are excluded.
- `npm --prefix frontend test` passed all 12 tests. `npm --prefix frontend run typecheck` and `npm --prefix frontend run build` passed under Node 24.21.0. Build output contained 53 modules. The existing demo Playwright suite passed all eight tests. A development-proxy check exposed a rewritten Host header that blocked local watch-level writes. Set Vite to preserve Host and added a regression check in `scripts/check_http.py`. That smoke suite passed, including same-origin validation and cross-origin rejection.
- Used Chrome against the development and compiled desk across widths of 1440, 390 and 320 px. Rendered the actual partial brief, the market-hours waiting state and alerts, and found no overflow or automated WCAG A/AA violations on the checked panels. Verified that the production UI saves, reloads and removes a test watch using an isolated SQLite database. Real-data screenshots are in the ignored `artifacts/desk/` folder. The real earnings tab was opened in the owner's Chrome.

## Historical replay in the dashboard on 30 November

The local `/history` page offers 84 blind scans across the October and November 2025 trials. Choose a time and stock to see the eligible shortlist, the completed cash candles, the previous session's level, and the indicator evidence. An explicit reveal displays the subsequent chart and the 30-minute scoring result. Both cohorts use the existing private minute archive and reconstructed availability timing. The replay needs no Kite login or data requests. The [Kite setup guide](ZERODHA_SETUP.md#what-the-500-credits-cover) records subscription duration and market-data limits.

- Recomputed `trial(directory, blind=True/False, cohort=cohort)` in the project virtual environment for both cohorts. Blind scan lists matched the scored scan lists and saved ledgers; outcomes and summaries matched both saved reports. October gave 3 level revisits in 8 candidate scans for each method. November gave 22 in 41 with indicators and 23 in 41 for distance alone. Counts include repeated observations and measure underlying-level revisits.
- The historical API reproduced the stored ranks and coverage at every scan stop and the top-choice outcomes for both methods. `.venv/bin/python -m unittest discover -s backend/tests -q` passed 69 tests; the existing Starlette deprecation warning persists.
- Installed the locked frontend dependencies with `npm ci` under Node 24.21.0 via `npm exec --package=node@24.21.0`. `npm --prefix frontend test` passed 9 tests and `npm --prefix frontend run build` typechecked and built 48 modules. `npm --prefix frontend run test:browser` passed all 8 existing demo browser tests after the in-progress historical CSS module was available.
- Exercised the historical UI in Chrome with the real archives at widths of 1440, 390 and 320 pixels. Verified explicit reveal and reset, chart selection, both periods, an empty shortlist, comparisons, navigation back to the demo, and zero external requests. Axe reported zero WCAG A/AA violations in the blind and revealed views after correcting the markup for the indicator definitions. Local screenshots are under `artifacts/history/`. `git diff --check` passed.
- Opened the blind ICICIBANK chart in the user's Chrome. For this run the frontend uses **http://127.0.0.1:5174/history** because another local application occupies 5173. FastAPI runs on loopback port 8000. The visual replay does not display live capture data or options returns.

## Kite account check and five-stock capture on 30 November

The account owner's Terminal screenshot confirms that the authenticated checker returned all 75 five-minute NSE:INFY cash candles for 10 October 2025. The first authenticated run of the new [five-stock collector](ZERODHA_SETUP.md#capture-the-first-chart-session) is pending.

The collector uses today's Kite NSE and NFO instrument lists to select eligible names from a five-stock pilot. It reads completed regular-session cash candles every five minutes with `--watch`, reports coverage, and saves actual receipt times and price revisions to a private SQLite database. The market-hours run will establish what coverage and publication delay this account sees. The dashboard still runs the synthetic replay.

- `.venv/bin/python -m unittest discover -s backend/tests -q` passed 66 tests, including simulated collection after a partial failure, opening and closing cutoffs, options membership, and point-in-time storage of corrections. Starlette emitted its existing TestClient deprecation warning.
- `python3 -m backend.app.kite_capture --help` succeeded. A pre-open `python3 -m backend.app.kite_capture --watch` exited before sign-in with the 09:20 IST start instruction. `git check-ignore private-data/kite/cash-candles.sqlite` confirmed Git excludes the database.
- `.venv/bin/python -m pip check`, `.venv/bin/python -m backend.app.validate` and `git diff --check` passed. No frontend or browser checks were run for this CLI change.

## App icon

The [app icon](../frontend/public/trade-research-icon.png) is available for manual upload to Kite Connect and is linked as the dashboard favicon. `file frontend/public/trade-research-icon.png` identified a 256 × 256 RGB PNG. A Python HTML and PNG header check verified that the favicon URL resolves to the asset and that the declared dimensions match. Upload to Kite was not tested.

## Zerodha onboarding on 29 November

The [setup guide](ZERODHA_SETUP.md) covers developer signup, one-month pricing, the app registration fields and a local connection check. The check uses the broker login, an NSE cash-stock quote and one completed historical INFY session. At this stage it had only been tested offline. The account owner's subsequent result is recorded above.

- `python3 -m backend.app.kite_check --show-redirect` printed `http://127.0.0.1:8765/kite/callback`. The `--help` command succeeded. A simulated browser exercised the actual loopback listener with fictional tokens.
- `.venv/bin/python -m unittest discover -s backend/tests -q` passed all 48 tests, including five new tests with mocked broker responses. They verify the login callback, token exchange, market-data requests, full five-minute session and errors. The existing Starlette deprecation warning persists. `.venv/bin/python -m pip check` and `git diff --check` passed. The paid service and real account were not used for these checks.

## Historical chart trial on 29 November

Two retrospective trials of underlying stock charts are complete. The first froze the chart rule and verified the blind replay. The follow-up widened the cohort on a later period after the first produced no simultaneous candidates. The [protocol, results, interpretation and reproduction commands](CHART_TRIAL.md) record both periods. A local blind chart and a subsequent reveal illustrate the first qualifying observation. The React dashboard still uses its labelled synthetic data. The live scanner and user review-time study are pending.

- Five October equities yielded 5,685 five-minute cash candles. Twelve November equities yielded 13,500, including the reference session. Source revision `fdad5c0686232eb49cf3f0036c575f67630bf744`. The separate official cash-day checks matched open, high and low for 5/5 October names and 11/12 November names. November ITC remained in coverage as excluded. The reports label archive availability as reconstructed.
- Ran `.venv/bin/python -m backend.app.chart_trial --directory private-data/chart-pilot --blind`, then the same command without `--blind`, followed by both modes for `--directory private-data/chart-november --cohort november`. Verified identical scan arrays before and after scoring in both periods. The October scan digest was `c81efa90d8bc31fbb2b6dd17c4c5bce7c4c5d18311e15b4fb51f7a24c5edc191` and November was `97a6182bf129e0fe2f6164b2187a2e6841d76d24450356479846209639a00c94`.
- `.venv/bin/python -m unittest discover -s backend/tests -q` passed all 43 backend tests. They include feature boundaries, calendar eligibility, future-price invariance and delayed scoring. The existing Starlette warning persists. `.venv/bin/python -m pip check` passed. The plot uses matplotlib in the local environment. Frontend and browser checks were not rerun for this offline study.

## Offline quarterly calendar pilot on 29 November

The command in [the data guide](../data/README.md#quarterly-results-calendar) builds a point-in-time brief from local notices and dated options eligibility. The bundled example uses fictional notices. The dashboard continues to show its original chart replay. Live notice collection, a 06:00 job and a Zerodha connection are pending.

A manual source check found a real weekend case. HDFC Bank's notice on 23 September 2025 scheduled its quarterly results meeting for Saturday 18 October, within the Friday 17 October through Monday 20 October window. Its later filing confirms the board approved the results on Saturday. An earlier NSE circular identifies October stock options for the bank. These archives establish the sequence of events. The app has no record of when it would have first received them in 2025. [Issuer notice](https://www.hdfc.bank.in/content/dam/hdfcbankpws/in/en/pdfs/board-meeting-intimation/Board_Meeting_October_18_2025_Financial_Results.pdf) · [NSE results filing](https://nsearchives.nseindia.com/corporate/ixbrl/INTEGRATED_FILING_BANKING_120973_18102025202322_iXBRL_WEB.html) · [NSE contract circular](https://nsearchives.nseindia.com/content/circulars/FAOP69840.pdf)

- Created an ignored environment using `python3 -m venv .venv` with Python 3.14.6 and installed `backend/requirements.lock`. `.venv/bin/python -m pip check` passed.
- `.venv/bin/python -m unittest discover -s backend/tests -q` passed all 32 tests, including seven calendar tests and the three FastAPI tests. The existing Starlette TestClient deprecation warning is still present.
- Ran `python3 -m backend.app.earnings_calendar --directory data/synthetic --as-of '2026-10-30T06:00:00+05:30'` and repeated at 06:10, 09:39 and 09:40 IST. The Friday window extended through Monday. EPSILON's Saturday date changed to Monday at 06:10 and BETA's published filing first appeared at 09:40. All reports were labelled synthetic.
- `.venv/bin/python -m backend.app.validate` validated the existing chart fixtures (6 instruments, 27 bars, 5 eligibility records and 2 evidence records). `git diff --check` passed. Frontend and browser checks were not rerun for this CLI change.

## Requirements review on 29 November

The project brief now records the daily quarterly-results window, intraday ranking priorities, and a proposed real-data trial. The paragraphs below document the October engineering milestone. Live feeds, a schedule, alerts and ChatGPT sign-in for this app are still proposed. This review changed documentation only.

- `git status --short --branch` showed a clean tracked working tree before the review.
- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest backend.tests.test_replay -q` passed all 22 replay tests.
- `PYTHONDONTWRITEBYTECODE=1 python3 -m backend.app.validate` validated the synthetic fixtures with 6 instruments, 27 bars, 5 eligibility records and 2 evidence records. The previously documented `.venv` was absent during the requirements review and recreated for the calendar pilot. The October validation results appear below.
- Reviewed the published NSE feeds, Zerodha pricing and login requirements, and OpenAI's local app integration. Data completeness, real-time coverage, account authorization for the research app and options performance still require a trial.

## Repository inspection

- The downloaded project lives in `Trade_Milestone_1_Starter/trade/`; neither it nor the outer folder initially contained Git metadata.
- `git ls-remote --symref https://github.com/rakshitachopade2-del/trade.git` succeeded and returned no refs, both before setup and after verification. No remote history existed to merge.
- Initialized `main` in the existing `trade/` directory and set `origin` to that URL, preserving all supplied application files. No global Git identity changes or history rewrites.
- This is now the user's local macOS working copy, replacing the earlier cloud-workspace handoff state.
- No broker, paid API, AI inference provider, production deployment or schedule is connected.

## GitHub synchronization

- Verified application committed locally as `d7e5179` (`Complete synthetic replay milestone and browser verification`).
- The first push returned HTTP 403 for the configured account `RakshitChopade26`. The user subsequently granted collaborator access.
- On 31 October 2026, `git push -u origin main` succeeded using the existing authentication, publishing `d7e5179` and the handoff update `dd5785d`. Local `main` now tracks `origin/main`; the authentication blocker is resolved. Global Git identity was not changed.
- The local frontend and backend were started successfully; the frontend returned HTTP 200 and `/api/health` returned `synthetic_demo` with `orders_enabled: false`.

## Current milestone

Milestone 1: synthetic research replay foundation implemented and locally verified. React/TypeScript dashboard, CSS modules, FastAPI read-only endpoints, strict CSV validator, deterministic as-of engine, five fictional underlyings and one benchmark, evidence availability, and documented local setup.

At 09:30 the fixture returns 0 qualified / 2 watching / 3 blocked. At 09:35 and 09:40 it returns 1 qualified / 1 watching / 3 blocked. BETA's synthetic quarterly evidence is unknown at 09:35 and available at 09:40; moving back removes it. DELTA has unknown eligibility, GAMMA is ineligible, and EPSILON has stale/incomplete bars. Eligibility does not imply contract suitability; all contracts remain unevaluated.

## Local setup and fixes

- Default system Python was 3.9.6, below the required 3.11. Installed uv temporarily with `python3 -m pip install --target /private/tmp/trade-bootstrap uv`, then installed Python locally with `/private/tmp/trade-bootstrap/bin/uv python install 3.12 --install-dir .python --no-bin --cache-dir /private/tmp/trade-uv-cache`.
- Created `.venv` with `.python/cpython-3.12.16-macos-aarch64-none/bin/python3 -m venv .venv`. Installed `.venv/bin/python -m pip install -r backend/requirements.lock` and `.venv/bin/python -m pip install --no-deps -e .` successfully. Keep `.python/`: this virtual environment uses that interpreter.
- Selected already-installed Node 24.21.0 using `source /opt/homebrew/opt/nvm/nvm.sh` and `nvm use 24.21.0`; `npm ci` succeeded. Default Node 24.13.0 caused engine warnings. Updated `.nvmrc`, README and package engines to match supported runtimes.
- Added Playwright, axe and Node type declarations as development dependencies with `npm install --save-dev @playwright/test @axe-core/playwright` and `npm install --save-dev @types/node@24`. Lockfile updated; npm reported zero vulnerabilities.
- Browser checks exposed insufficient sidebar/selected-row text contrast and a replay label hidden from accessibility tools below 360px. Increased contrast and kept the narrow-screen label accessible using visually hidden CSS.
- Added a repeatable browser suite, included its TypeScript in typecheck, and ignored local Python runtimes and browser artifacts. Initial browser failures and a missing Node-types error were corrected before the final passing runs.
- Sandbox DNS/server restrictions blocked initial install and HTTP/browser attempts. Authorized reruns with network/loopback access succeeded; these infrastructure failures are not counted as passing checks.

## Validation

Final successful commands from the repository root (frontend commands use Node 24.21.0):

- `.venv/bin/python -m unittest discover -s backend/tests -v`: **25 passed**.
- `.venv/bin/python -m backend.app.validate`: valid bundled fixtures; **6 instruments, 27 bars, 5 eligibility records, 2 evidence records**.
- `.venv/bin/python -m pip check`: no broken requirements.
- `npm --prefix frontend test`: **6 Vitest/jsdom tests passed**.
- `npm --prefix frontend run typecheck`: passed, including browser test/config files.
- `npm --prefix frontend run build`: passed; **44 modules**, production assets generated in ignored `frontend/dist/`.
- `npm --prefix frontend run test:browser`: **8 passed** in 25 seconds with installed Google Chrome. Desktop 1440×1000, tablet 768×1024, mobile 390×844 and narrow mobile 320×740.
- `.venv/bin/python scripts/check_http.py`: passed all three replay times through the actual Vite proxy and FastAPI, including `orders_enabled: false`.

Browser verification covers replay counts, no post-range confirmation at 09:30, ALPHA qualification at 09:35, BETA evidence appearing at 09:40 and disappearing on rewind, unknown financials, all three exclusion types, unevaluated contracts, keyboard skip navigation and candidate selection. The suite actually stops its own backend, verifies refresh and page reload clear results, then restarts it and verifies Retry connection recovers. Expected proxy connection errors occur during that outage test.

Axe WCAG A/AA automated checks reported zero violations in the checked ALPHA, unknown-financials BETA and offline states at all four widths. Horizontal overflow checks passed. Rendered screenshots for desktop, tablet, mobile and narrow layouts plus the mobile offline state were visually inspected: panels, controls, charts and evidence remained intact without clipping or overlap. Screenshots are retained locally in `artifacts/browser/`, excluded from Git.

Test environment: macOS arm64, Python **3.12.16**, Node **24.21.0**, npm **11.19.0**, Chrome **156.0.8078.80**, Playwright **1.64.1**, axe **4.14.0**, React **19.3.1**, Vite **7.3.7**. Starlette still emits its non-failing httpx TestClient deprecation warning.

The previously outstanding visual browser verification is complete for Chrome and emulated viewports. Safari, Firefox, physical mobile devices and a full assistive-technology audit were not tested. No real market dataset, historical trading-performance study, broker connection, AI integration, production deployment or profitable strategy has been validated.

## Local app

Start the backend from `trade/` with `.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`. In another terminal, run `nvm use` from `trade/`, then `npm --prefix frontend run dev -- --port 5173 --strictPort`.

Open **http://127.0.0.1:5173**. Both development processes must remain running. Stop them before running the HTTP or browser suites, which own ports 8000 and 15173.

## Next market-hours verification

Sign in to the full-universe scanner from the daily desk and inspect the first complete session's coverage, observed cutoff-to-publication delay, alert frequency and any missing symbols. Use the blind historical comparisons and then prospective observations to assess whether the shortlist reduces review time.
