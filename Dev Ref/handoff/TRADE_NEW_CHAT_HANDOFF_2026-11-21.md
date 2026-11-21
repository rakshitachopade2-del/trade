# Trade project — complete handoff for a new AI chat

Updated and reconciled against the actual Mac working copy: **21 November 2026, Asia/Kolkata**. Owner: **Rakshit**.

**This revision supersedes the earlier same-date handoff that treated the Infosys review as not yet executed.** That review is complete locally; owner reconciliation and subsequent intake are pending. The file is a local, uncommitted handoff, not a claim that GitHub contains the latest private-work status.

This document transfers the project goal, decisions, completed software, genuine-data experiment, evidence limitations, local-file locations, operating rules and next task. Read it before proposing new work. It is a continuity document, not a new trading recommendation or an instruction to activate services.

Quick navigation: [current position](#1-start-here-the-current-position), [authorization](#4-authorization-and-limits), [built software](#5-what-has-been-built), [verification history](#6-verification-history--keep-scopes-separate), [current gaps](#8-current-gaps-and-the-evidence-each-needs), [filing packet](#10-existing-public-source-pack-and-infosys-filing), [next bounded task](#11-immediate-continuation-review-first-then-the-authorized-import), [manual versus automated work](#12-manual-versus-automated-work-remaining), [future roadmap](#16-what-is-not-built-and-the-future-sequence), [paste into new chat](#21-message-the-owner-can-paste-into-the-new-chat).

## 1. Start here: the current position

The project is a private Indian stock-options **research and decision-support application**. The owner will make each trading decision and enter every order manually in the broker terminal.

**What is complete:** Milestone 1's synthetic research/replay foundation; Milestone 2A's offline sample importer, provenance records and independent data-coverage panel; and the correction that makes financial figures genuinely optional. Genuine manually exported candles have also been imported, and the three dated stock-options eligibility reviews have been confirmed.

**What is incomplete:** Overall genuine-data coverage and verification. The latest recorded run accepted **36/36 candles**, but returned **exit 1 / partial** because four evidence dimensions remain pending. No trading edge has been established.

**Immediate next action:** Present the already completed Infosys filing review packet to the owner for scoped reconciliation. The PDF hash/size, page-19 comparisons and draft schema have been checked; do not repeat acquisition or packet preparation. No owner confirmation of this filing has been received. After the owner confirms the comparisons and authorizes the next import/selection, copy evidence into a fresh ignored bundle and reuse the existing importer. Until then, preserve the currently selected report and all pending flags.

The finished automation is the engineering foundation and bounded offline intake. **Most of the eventual live trading-research automation has not been built.** There is no live market feed, automated morning briefing, scheduled full-universe scan, AI inference pipeline, options-contract assessment, strategy-performance evaluation or automated trading.

### Current status in four distinct layers

| Layer | Current position | What it establishes |
| --- | --- | --- |
| Software | M1, M2A and optional-figures correction implemented and checked | The exercised software behaviors work under their recorded tests |
| Candle intake | 36/36 accepted, four series with nine intervals each | Structural coverage of the bounded sample |
| Evidence completeness | Partial, exit 1 | Remaining provenance/documentary reviews are visible and unresolved |
| Trading value | Not established | No measured profitability, win rate, options P&L or reliable live decision advantage yet |

Do not collapse these layers into “the system is complete” or “the strategy works.”

## 2. Source of truth and freshness

### Repository and local workspace

| Item | Location / identity |
| --- | --- |
| Public code repository | https://github.com/rakshitachopade2-del/trade |
| Active feature branch | `feat/milestone-2a-local-intake` |
| Latest feature commit verified for this handoff | `424abfcfa2cfc34188cc127b58e81caac5817798` |
| Local main and cached origin/main references | `a407e043e781d4d5e88794173f046c5d04ba6477` |
| Owner's macOS repository | `/Users/rakshitchopade/Downloads/Trade_Milestone_1_Starter/trade` |
| Local app | http://127.0.0.1:5173 |
| Local coverage panel | http://127.0.0.1:5173/#data-coverage |
| Backend | Loopback port 8000 |
| Market/display timezone | `Asia/Kolkata` |

This revision inspected the **actual Mac workspace** named above, its Git history, source/contracts, local saved coverage report, filing packet and verification receipts. HEAD and locally cached `origin/feat/milestone-2a-local-intake` both resolve to `424abfc`; local `main` and cached `origin/main` resolve to `a407e04`. No network fetch or fresh remote-state check was performed in this revision. Earlier publication is recorded in status/history; cached refs alone are not a fresh GitHub verification.

At the start of this revision, `git status --short` was:

```text
 M docs/STATUS.md
?? "Dev Ref/Trade_Public_Data_2026-11-01/"
?? "Dev Ref/handoff/"
```

The existing 16-line tracked status addition records both the successful local Infosys packet and its earlier failed retrieval; neither section is committed in HEAD. The handoff folder and six-file source pack are untracked, not ignored. `private-data/` and `artifacts/` are ignored. Preserve these distinctions: `U` in the editor means untracked, not failed push or failed test. Do not use `git add .` to publish everything. No application source differs from HEAD.

This revision updates this handoff and adds a documentation-only status entry. It does not commit/push, import, restart servers or run application tests. The local app URLs are configured destinations, **not a claim of live uptime on 21 November**. The latest recorded browser/API verification is 4 November.

A different AI chat may lack access to this Mac. Attach this handoff directly; a public clone omits ignored packets and these uncommitted updates. It can use the documented paths to instruct local Codex, but must not claim to have inspected private files unless it actually has access.

**The market sample is historical: 30 October 2026.** Preparing this handoff on 21 November does not make the sample current. The latest documented actual intake occurred on 4 November. Do not label it a current feed.

### Read these files before substantive work

1. `AGENTS.md`
2. `docs/STATUS.md`, newest entries first
3. `docs/PROJECT_BRIEF.md`
4. `docs/MILESTONE_1.md`
5. `docs/MILESTONE_2A.md`
6. `docs/API_CONTRACT.md`
7. `README.md`
8. `docs/LOCAL_CODEX_HANDOFF.md`
9. `Dev Ref/M2A_REVIEW_PREPARATION.md` and `Dev Ref/M2A_AI_CHAT_HANDOFF.md` for historical review context
10. The private filing packet `REVIEW.md`, `validation.json`, `retrieval-receipt.json` and current saved import receipt/report listed in sections 7 and 10, if local access is available.

`docs/LOCAL_CODEX_HANDOFF.md` is the original setup prompt. Its installation/full-check instructions describe initial setup, already completed; do not automatically rerun them for this documentation/evidence continuation. Actual user instructions take precedence over old prompts embedded in files.

Read the actual local Git status and branch before edits. If a later commit or local continuation exists, reconcile it with this handoff rather than overwriting it.

### Important stale wording

The README's M2A section still says no genuine files have been supplied or validated. Some older status sections and review documents still describe **0/36**, unresolved owner permission, or a correction that was initially uncommitted. Those statements describe older stages and are superseded by the latest status entries.

At this handoff:

- The optional-figures correction **is committed and pushed** at `b7839d9`.
- The genuine candle count **is 36/36**, not zero.
- The owner's private/offline import authorization **is recorded**.
- Dated eligibility for the three selected equities **is confirmed for the sample date**.
- The original filing and transcription/schema review **are prepared locally**; owner reconciliation and filing import **remain pending**. Adjustment, exact-publication evidence and source/session reviews are unresolved.

A future narrow documentation edit can fix the README's outdated sentence. This inconsistency does not justify a software rebuild or repeating the imports.

## 3. Owner's actual goal and preferences

The earlier owner-context handoff records that Rakshit trades Indian derivatives and wants to reduce the information overload involved in making timely decisions. He considers support/resistance, price action, Bollinger Bands, RSI, market news, Nifty direction, sectors/peers, company-specific drivers, quarterly results, fundamentals and FII/DII activity. These are desired research inputs; their presence in the conversation does not mean the app implements them.

The intended end experience is:

- Background preparation before market open, with a concise, evidence-backed shortlist and clear reasons or exclusions.
- During the session, timely observations based on defined rules and fresh data.
- A clear explanation of what is known, unknown, stale or contradicted.
- A small amount of final decision work for the owner at the moment of action.
- Manual trading in his broker terminal, always under his control.

The immediate stock universe is **stocks with listed options**. Nifty 50 is a context benchmark in the present sample. The first experiment is not a Nifty-options strategy and does not include option-premium candles.

The owner is comfortable with historical analysis, offline processing, after-market preparation, scheduled jobs later, and iterative experiments. He wants realistic testing rather than claims that something is impossible or profitable based only on an AI's framing. He is cost-conscious and willing to pay modest data costs if their coverage and value are demonstrated first.

He already reported subscriptions to ChatGPT Pro, Claude Pro and Gemini Pro. No upgrade, custom-model training, multi-agent trading service or paid inference subscription has been selected. The repository works independently of a chat session. Subscription-based coding/research assistance is distinct from production app inference. Do not promise that an ordinary chat subscription supplies an unattended API, or build against a private session interface. Recheck supported integration options if that becomes an actual task.

Personal background, subscription/account history and research leads below preserve the prior supplied handoff. They were not independently reverified on 21 November and are not fresh account-state or vendor-price claims. The source-backed current engineering and private-work state is identified separately.

### Working style the next AI should preserve

- Give a short answer first. If local tools are available and the work is authorized, do it; otherwise give one precise local-Codex prompt. Do not bounce the owner between AI chats for work you can finish yourself.
- Do the preparation that can be automated before asking the owner to review something.
- Ask for only the missing decision or confirmation that actually matters.
- Avoid repeatedly asking for the same account information or authorization.
- Do not send the owner back to collect data already supplied.
- Prefer one bounded next step over a broad new architecture discussion during evidence collection.
- Keep a detailed record without burying the immediate action in a long response.
- If a question is empirical, define a feasible experiment and its acceptance criteria.
- Never turn the user's optimism or a bullish story into a prediction of profit.

### Research principles already settled

Company quality, strong results and low valuation can be useful context. They do not establish downside protection for a call option. Stock/market/commodity relationships are empirical, time-dependent relationships; they are not one-for-one laws. An option can lose despite an underlying move because of premium, volatility, time decay, spread, expiry and timing. Scalping has not been established as safer or profitable here. The conversation's broad retail-loss percentages were motivations, not verified performance targets for this project.

Deterministic numerical features belong in code. A future LLM may help extract or explain sourced evidence, but it should not fabricate prices, fill gaps, silently confirm reviews or assign an unsupported success probability.

## 4. Authorization and limits

### Already authorized / settled

- Local development and testing within the agreed prototype scope.
- Preservation and inspection of local files and public repository state.
- The owner explicitly approved private, offline import and retention of the four manually exported Kite CSVs on **4 November 2026**.
- That authorization is recorded in the import manifest's retention basis. **Provider permission was not independently verified.** Keep both facts separate.
- The owner confirmed the three displayed dated NSE stock-option matches with: **“Yeah, I confirm that they are correct.”** This applies only to that eligibility review.
- Public documentation/status commits were previously pushed under the owner's instructions. Those were scoped historical actions. The current request is to update this local handoff; it does not request a commit/push, broker action or new intake. If publication is later requested, review and stage only intended non-private files; never infer permission to publish the private inputs.

The earlier request to raise a Zerodha support ticket was a data-use-policy question, not a technical inability to import CSVs. The owner then gave the private/offline authorization above, and the import was completed. **Do not reopen that resolved owner-authorization blocker.** Do not rewrite the record to claim independently verified provider permission either.

### Approval ledger — do not merge distinct confirmations

| Decision | Actual evidence | Applies to | Does not authorize |
| --- | --- | --- | --- |
| CSV retention | Owner authorization dated 4 November 2026; preserved in manifest/receipt | Originals and normalized copies on the Mac for private offline research | Provider-permission attestation, redistribution or broker connection |
| Eligibility | Owner: “Yeah, I confirm that they are correct.” | The three displayed NSE stock-option matches for 30 October | Filing, source/session or adjustment review |
| PDF provision | Owner supplied the Downloads PDF in response to the failed acquisition | Continuing the bounded hash/page/schema review | Reconciliation, importer run or report selection |
| Filing review | No subsequent scoped confirmation received | Pending | Do not set reconciled or invent a reference |
| Current handoff | Owner explicitly asked to update this MD file in depth | Local documentation and read-only verification needed for accuracy | Commit/push, live integrations or automatic continuation into later milestones |

### Still require corresponding explicit instruction

- Connecting or authenticating a broker/API application.
- Activating or purchasing data services, AI APIs or subscriptions.
- Deployment or scheduled cloud work.
- Trading, order creation/cancellation, GTT or automatic execution.
- Sending messages or support requests on the owner's behalf.

Do not request passwords, API secrets, access tokens or OTPs in chat. Do not change global Git identity, force-push, rewrite history or publish private data. No current task requires any of these actions.

## 5. What has been built

### 5.1 Milestone 1 — synthetic engineering replay

Implemented with React + TypeScript, separate CSS modules and Python/FastAPI. No Framer Motion. Numerical logic is kept in dependency-light pure functions.

The research desk contains five fictional underlyings and a fictional benchmark. It presents a candidate list, qualification/watching/exclusion states, relative returns, a completed-price chart, reasons, source/evidence context and a replay clock. Synthetic labels are explicit. The chart is not a forecast or an option-price estimate.

The versioned rule is `opening-range-v0.1`:

1. Use exactly the first three five-minute session bars to form the initial 15-minute opening range.
2. Use only completed bars whose end and availability times are at or before the replay clock.
3. Compare the latest completed stock close with the opening-range high.
4. Compare stock and benchmark returns from their respective first session opens at the same bar end.
5. A qualifying example needs a confirmed close above the range and positive relative return, with required data and eligibility present.
6. Missing/stale information or unknown/ineligible listed-options status blocks qualification.

Qualified candidates rank deterministically by observed relative return, then symbol as tie-breaker. This is a research ordering, not expected profit or a probability score. Fundamental evidence is presented separately and does not change this ranking.

The synthetic clock demonstrates point-in-time behavior:

| Replay time | Expected fixture state |
| --- | --- |
| 09:30 IST | 0 qualified, 2 watching, 3 blocked; the range has just completed |
| 09:35 IST | 1 qualified, 1 watching, 3 blocked |
| 09:40 IST | Same screen counts, with later synthetic evidence now available |

BETA's later evidence appears at 09:40 and disappears on rewind. DELTA has unknown eligibility, GAMMA is ineligible, and EPSILON has stale/incomplete bars. Missing financial information stays unknown.

All options-contract statuses remain **`not_evaluated`**. There are no trade buttons or broker operations. The UI explicitly separates a qualifying underlying from an actionable option contract.

The backend's genuine failure/recovery path was exercised. A failure displays an error rather than substitute prices.

### 5.2 Milestone 2A — bounded offline intake and coverage

This is already implemented. It should be reused.

- CLI: `.venv/bin/python -m backend.app.intake INPUT_DIRECTORY`
- Optional output root must stay inside ignored repository `private-data/`.
- Strict manifest, stock-list, candles and filing schemas.
- Explicit symbol mapping, source metadata, timezone and timestamp convention.
- Exactly three selected equities plus NIFTY50 spot, nine intervals each.
- Duplicate detection, invalid-row diagnostics, missing-volume distinctions and no price filling.
- SHA-256 file hashes, original-byte retention when permitted, normalized data and actual ingestion timestamps.
- New immutable run directories, with `report.json`, `report.txt`, `originals/` and `normalized.json` where applicable.
- An independently configured, sanitized, read-only `/api/data-coverage` route.
- A Data coverage panel displaying dataset nature, counts, gaps and review states.
- Manual filing metadata, publication precision, optional figures and guarded YoY calculations.

The importer does **not** fetch source URLs, scrape providers, resolve instruments through an exchange service, parse arbitrary exchange documents, run OCR, call an LLM or infer manual confirmations.

The API exposes only a validated coverage projection. It does not serve raw candles, financial values, source documents, hashes, private references, local paths or account details. There is no upload route, browser-selectable filesystem path or source-URL-fetch endpoint.

**Imported real data does not feed the M1 research screen.** The synthetic research replay and genuine coverage panel are separate paths. Connecting genuine observations to research calculations is future work that needs its own explicit design and validation.

### 5.3 Optional-financial-figures correction — complete

An earlier implementation wrongly blocked overall coverage when no optional current financial values were provided. The correction at `b7839d9` removed that gate in the intake/completion validation and corresponding frontend behavior.

- Zero optional figures now allow **otherwise complete** coverage.
- `figures_present` remains a count from 0 to 3, not a financial value.
- Omitted values, explicit nulls, or valid figure objects with null current values stay unknown.
- Supplied figure objects still undergo strict validation.
- All other filing/document/source/publication-support/reconciliation and coverage requirements remain.
- Reconciliation is never marked automatically.
- Old reports are immutable and still display their old `filing_figures_missing` gap. A new run is required to reflect corrected behavior.

This correction is finished, committed and pushed. Do not implement it again or invent a number to satisfy an obsolete gate.

## 6. Verification history — keep scopes separate

These are historical results recorded in repository status and local-Codex handoffs. They were not rerun for this document.

| Stage | Recorded checks |
| --- | --- |
| M1 | 25 backend tests, 6 frontend tests, 8 Chrome browser checks; fixture validation, typecheck, build, HTTP proxy integration and dependency check |
| M2A initial implementation | Full backend discovery: 45 passed; 12 frontend tests; 12 browser checks; fixture validation, CLI boundaries, typecheck, build, HTTP integration, diff checks |
| Optional-figures correction | Targeted `backend.tests.test_intake`: 25 passed; 17 frontend tests; 8 affected coverage/browser checks; typecheck, build, preservation checks, diff checks |
| Genuine candle intake | Actual CLI run, selected-row and provenance checks, API/report equality and local Chrome coverage-panel verification |
| Eligibility-confirmed intake | Fresh actual CLI run, 36 unchanged normalized bars, three confirmed eligibility rows, API/report equality and unchanged synthetic research verified locally |
| Infosys review packet, 4 November | Exact PDF hash/size; page-19 visual/text review; existing Filing schema/time checks; three quarterly comparisons; pending flags; Git ignore; 260 prior files preserved. No importer or full-suite run |
| This handoff, 21 November | Read existing reports/receipts and repository state; recompute local PDF identity; check documentation consistency, referenced local paths, privacy and preservation. No new software test or intake result |

The current browser source contains four test cases across four configured viewport projects (16 configured executions), including the optional-figures regression. This is a source inventory, not a claim that 16 checks were rerun or passed. README still describes the initial M2A twelve checks.

Do not call the correction's targeted 25 backend tests a newly run full backend suite. The later evidence-only runs did not require full unit/build reruns when application code was unchanged.

Desktop, tablet, mobile and 320px narrow layouts were checked with Chrome/emulated viewports. Contrast and narrow-screen accessibility defects were fixed in M1. Checked accessibility states had no automated axe violations. Safari, Firefox, physical devices and a full assistive-technology audit remain untested.

The documented local runtime was Python **3.12.16**, Node **24.21.0** and Chrome **156.0.8078.80**. These are observed historical environment versions, not a recommendation to replace a working environment. Reuse the existing environments and lockfiles.

## 7. Genuine sample — what is already supplied

### Sample definition

| Canonical instrument | Meaning | Selected bars |
| --- | --- | --- |
| `INFY` | NSE cash equity, Infosys | 9 |
| `RELIANCE` | NSE cash equity, Reliance Industries | 9 |
| `HDFCBANK` | NSE cash equity, HDFC Bank | 9 |
| `NIFTY50` | Nifty 50 spot index; context benchmark | 9 |

Session: **30 October 2026**. Interval: **five minutes**. Opening window: **09:15–10:00 IST**.

Selected bar starts are `09:15`, `09:20`, `09:25`, `09:30`, `09:35`, `09:40`, `09:45`, `09:50`, `09:55`. A 10:00-start bar is outside this experiment.

These four series are a deliberately small coverage experiment. They are not the final universe and are far too small to establish a strategy's performance. The owner offered to help provide a broader stock list later; do not ask for it as a prerequisite to the current filing task.

### Original export files

The following are the successful manual Kite ChartIQ exports identified in the conversation and local handoff:

| File | Important detail |
| --- | --- |
| `INFY (20261103114500000 _ 20261029122000000) (1).csv` | Corrected version includes Volume; use this rather than the earlier INFY file without Volume |
| `RELIANCE (20261104151000000 _ 20261028151000000).csv` | Cash-equity source export |
| `HDFCBANK (20261104151000000 _ 20261028151000000).csv` | Cash-equity source export |
| `NIFTY 50 (20261104151000000 _ 20261029101000000).csv` | Spot index, mapped explicitly to `NIFTY50` |

The Mac status identifies the export location as `Downloads/re (1)/`; preserved byte-identical originals are also in the private import bundle. Prefer those preserved bundles and their receipts over guessing which Downloads copy is current.

Raw exports contained Date, OHLC, Volume and additional chart-indicator columns. They did not contain an instrument column. Symbol mapping was therefore attributed to the owner's identification and filenames, not to an independently embedded instrument ID.

Raw date strings explicitly contained GMT+0530, for example `Fri Oct 30 2026 09:15:00 GMT+0530 (India Standard Time)`. The conversion preserved the raw timestamp text and original row location. Equity volume thousands separators were removed for integer parsing, with originals retained.

All nine index volume zeroes were preserved as **0 / `provider_zero`**. They were not changed to blanks, fabricated trading volume or missing-price flags. There is no spot-index VWAP calculation.

The bar-start interpretation follows the requested sample and observed 09:15 session starts. Independent source review of the provider convention remains pending. Do not claim that a successful parse independently proves the provider convention.

### Current private run

Paths below are relative to the owner's Mac repository and were inspected there during this revision. They will not be present in a public Git clone.

Current bundle:

```text
private-data/kite-eligibility-confirmed-20261104T124020712870Z/
```

Current documented selected report:

```text
private-data/kite-eligibility-confirmed-20261104T124020712870Z/imports/20261104T124021809148Z-4c49bd8c9e95/report.json
```

Actual ingestion: **2026-11-04T12:40:21.809148Z**, equivalent to **4 November 2026, 18:10:21.809148 IST**.

Result: **exit 1 / partial**, all four instruments **9/9**, total **36/36**. Eligibility review is confirmed for the three equities. Normalized candles, including Nifty volume zeroes, match the prior import. Earlier files were preserved; the local continuation recorded verification of 26 prior files by SHA-256 and modification time.

The documented backend PID was 63237 at that time. **Do not assume it is still running or act on that PID now.** Verify current processes and working directories before stopping or restarting anything.

### Earlier genuine run — preserve as history

```text
private-data/kite-chartiq-20261030-20261104T110254383974Z/
private-data/kite-chartiq-20261030-20261104T110254383974Z/imports/20261104T110313400608Z-4ec8a7f608b0/report.json
```

That bundle contains `raw-exports/`, prepared `input/`, and `conversion-receipt.json` with original row numbers, raw strings, mapping basis and transformations. Actual ingestion was **2026-11-04T11:03:13.400608Z**, or **16:33:13.400608 IST**. It had the same 36 candles but still had pending eligibility review.

The older `private-data/real-sample/` directory was initially empty scaffolding and produced 0/36. It is not the latest successful candle bundle. Do not overwrite it or restart preparation there merely because an older instruction mentions it.

## 8. Current gaps and the evidence each needs

The latest report has **exactly** these remaining gap codes:

| Gap | Meaning | Next useful evidence |
| --- | --- | --- |
| `filing_missing` | No genuine filing is included in the selected run | Verified PDF/checked metadata already exist in the private packet; owner reconciliation and an authorized fresh import remain |
| `adjustment_unknown` | Candle adjustment basis is unknown | Provider methodology and sample-specific evidence sufficient to describe these exports honestly |
| `source_review_pending` | Source/mapping/convention review has not been confirmed | A concise review packet covering source, identities, timezone, timestamp convention and provenance, followed by the required review |
| `session_review_pending` | Normal-session review for the sampled window has not been confirmed | Official date/session evidence and the required scoped review |

The required filing dimensions are currently hidden behind the fact that the filing is absent. After a date-only, unreconciled filing is imported, the report may replace `filing_missing` with narrower publication/reconciliation gaps. That is evidence progress, not a regression. Do not promise that adding the PDF makes the report complete.

Supported exact publication evidence and an explicit filing reconciliation reference remain required by the existing definition of `coverage_complete`. Optional financial figures are not required. If exact publication cannot be supported, leave the report partial and explain the limitation. Do not silently weaken the completion contract to obtain a green status.

## 9. Eligibility evidence — already completed for this sample

An official NSE F&O bhavcopy was downloaded locally and compared with the existing source pack. The original ZIP and extracted CSV matched their expected identities. Three exact stock-option rows were prepared for review, then confirmed by the owner.

Source:

```text
https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_20261030_F_0000.csv.zip
```

| Artifact | Byte length | SHA-256 |
| --- | --- | --- |
| Original ZIP | 1,066,684 | `99da5162c5e18aa4f79183a0c546780d07d5c1dedfbbcb5f1a0fbf55af28158b` |
| Extracted CSV | 6,168,700 | `032c95541aa0dcef0770818b87d5d33d415da5010a13410dc243dc466781c706` |

Local acquisition: **2026-11-04T11:53:56.935580Z**. Pending review packet, preserved after confirmation:

```text
private-data/eligibility-review-20261030-20261104T115356935998Z/
```

The packet includes original bytes, acquisition receipt, `review-rows.csv`, `eligibility-review.json`, `REVIEW.md`, and `eligibility-evidence-pending.json`. The newer confirmed bundle records the owner confirmation separately in `owner-confirmation.json`.

Historical row locators from the reviewed packet are recorded here for navigation, not as trade suggestions:

| Symbol | Contract name | Contract identifier | Physical CSV line, including header |
| --- | --- | --- | --- |
| INFY | `INFY26NOV1200CE` | 104808 | 24193 |
| RELIANCE | `RELIANCE26NOV1200CE` | 125987 | 17995 |
| HDFCBANK | `HDFCBANK26NOV700CE` | 97526 | 25680 |

Consult the actual packet for all reviewed fields. These rows establish retrospective stock-option evidence for the stated session. They do not prove pre-open availability, a current listing, a ban-status decision, liquidity or the suitability of those contracts for a trade.

The separate source-pack contract-master reference was not re-downloaded in that local task:

```text
https://nsearchives.nseindia.com/content/fo/NSE_FO_contract_30102026.csv.gz
```

Its historical expected byte length was 1,794,320 and expected SHA-256 was `075235b05f0187ed831931daebf8d110ea7927573ae16b475621b65efb580117`. Treat that as a pack reference, not a newly verified file. The current next step does not require fetching it again.

## 10. Existing public-source pack and Infosys filing

### Pack location and contents

Local owner directory:

```text
Dev Ref/Trade_Public_Data_2026-11-01/
```

Original delivered archive: `Trade_Public_Data_2026-11-01.zip`.

The pack has six reference/draft files:

1. `READ_ME_AND_CODEX.txt`
2. `stocks.txt`
3. `nse_option_evidence.csv`
4. `source_manifest.json`
5. `eligibility_evidence_draft.json`
6. `filing.json`

The original pack contained references and transcribed drafts, **not** the original PDF, original NSE CSV or candle exports. Do not mistake a link or draft JSON for the original evidence. Preserve its bytes as a prior artifact.

If the Mac copy is missing, the previously delivered archive can be requested or found in the owner's file collection. Its recorded native file ID is `libfile_a3c6a9dbdb588191ab0e17f9c0b39fa8`. This is a recovery locator, not proof that a new chat can access the same file automatically. The historical ZIP identity was 5,639 bytes, SHA-256 `e4c2202116e0b98e88fe0f10547aa8f9f47c654b6a76d794772434c1576f9bdb`.

### Exact original already verified locally

Issuer quarterly-results page:

https://www.infosys.com/investors/reports-filings/quarterly-results/2026-2027/q2.html

Original 20-page results and auditors' reports PDF:

https://www.infosys.com/investors/reports-filings/quarterly-results/2026-2027/q2/documents/q2-and-h1-fy27-financial-results-auditorsreports.pdf

Historical source-pack expected identity:

| Field | Expected value |
| --- | --- |
| Suggested local basename | `INFY_Q2_FY27_results.pdf` |
| Page count | 20 |
| Byte length | 1,107,041 |
| SHA-256 | `3a0a99c7f4e2de47058349702282557a3456e99ec2f561aabd4ca64188105b90` |
| Earlier cloud acquisition recorded in the pack context | `2026-11-01T12:30:08.317754Z` |

The local PDF now **matches both expected size and SHA-256 exactly**, rechecked from disk for this handoff. The pack's 1 November timestamp remains a separately attributed historical claim, not the Mac's retrieval or intake timestamp. The actual local receipt and limitation are recorded below.

A much larger board-outcome document was considered earlier. Use the chosen 20-page file; the larger approximately 26.7 MB document exceeds M2A's 10 MiB per-file limit. Do not expand intake limits merely to switch documents unnecessarily.

### Checked transcription — ready for owner review

On 4 November, local Codex checked text and a locally rendered image of PDF page **19 of 20** from the hash-matched bytes. These comparisons matched the draft, with no discrepancy:

| Figure | Quarter ended 30 September 2026 | Quarter ended 30 September 2025 | Unit |
| --- | --- | --- | --- |
| Revenue | 49,244 | 44,490 | INR crore |
| Profit attributable to owners | 7,823 | 7,364 | INR crore |
| Diluted EPS | 19.30 | 17.74 | INR per share |

Scope: **consolidated**. Accounting basis: **Ind AS**. Period: **Q2 FY27**, quarter end `2026-09-30`.

The comparison uses the **first and third columns** on that page. The middle column is a half-year period. Do not substitute it for the prior-year quarter. Also do not substitute total profit for profit attributable to owners; those are different rows.

The existing packet establishes local byte identity and a checked transcription. It does **not** constitute owner reconciliation. Exact row hierarchy: `Revenue from operations`; `Profit attributable to:` → `Owners of the company`; `Earnings per share (par value ₹5/- each)**` → `Diluted (in ₹ per share)`. EPS is not annualized according to the page footnote. The fresh packet draft is byte-identical to the original pack draft; only the supporting review evidence was added. No change to the source pack was needed.

### Publication precision

The issuer page supports a results-announcement **date of 23 October 2026**. The current draft should retain:

```json
{"precision":"date_only","date":"2026-10-23"}
```

There is no supported exact dissemination timestamp in the current packet. Times posted for the press conference or earnings call are event times, not proof of when the filing became public. PDF creation times, digital signatures, board-meeting end, download time and importer time do not substitute for publication time. Do not fabricate midnight or 09:15 as an exact value.

### Completed local continuation — authoritative packet

```text
private-data/infosys-filing-review-local-20261104T130913746322Z/
```

| File inside packet | Purpose |
| --- | --- |
| `INFY_Q2_FY27_results.pdf` | Byte-identical verified original, 20 pages |
| `filing.json` | Schema-checked `local-filing-v1` draft, transcribed, not reconciled |
| `REVIEW.md` | Short comparison table, scope/units/period explanation, limitations and next action |
| `page-19.png`, `page-19.txt` | Local rendering and text from the verified PDF |
| `extract-page.swift` | Local PDFKit extraction/rendering helper; no app dependency added |
| `retrieval-receipt.json` | Source URL, user-supplied origin path, byte/hash match and timing limitations |
| `publication-evidence.json` | Issuer results-page observation and date-only support; not a raw HTML archive |
| `validation.json` | Actual schema/time/hash/comparison checks and explicit unrun checks |
| `preservation-before.json`, `preservation-check.json` | 260 earlier private/source-pack/selection files preserved by hash, size and mtime |

PDF originally supplied by owner at:

```text
/Users/rakshitchopade/Downloads/q2-and-h1-fy27-financial-results-auditorsreports.pdf
```

Local receipt time: **2026-11-04T13:09:13.746322+00:00**, or **18:39:13.746322 IST**. Schema/comparison checks recorded at **2026-11-04T13:10:03.485611+00:00**. The actual browser/network retrieval time was not supplied and remains null/unknown. Filesystem mtime is retained as metadata but is not retrieval evidence. Do not backfill a supposed exact download time.

The earlier automated request to the exact issuer URL returned HTTP 403. Its stopped packet remains at `private-data/infosys-filing-review-20261104T125223615163Z/`; earlier sandbox-failure evidence also remains untouched. This historical failure is resolved for **byte verification** by the user-supplied matching file; it is not a current acquisition blocker.

Packet states:

```json
{
  "publication": {"precision": "date_only", "date": "2026-10-23"},
  "transcription_status": "transcribed",
  "reconciliation_reference": null
}
```

The original PDF, checked JSON and a completed review are present. No importer was run for the filing, and no new report was selected. The selected report still truthfully says `filing_missing`. No application change, full suite/build/browser rerun, commit or push occurred during that packet task. The current handoff inspection also does not perform those actions.

Navigation pointers in ignored artifacts:

- `artifacts/infosys-filing-review/local-packet-path.txt` → successful user-supplied packet.
- `artifacts/infosys-filing-review/packet-path.txt` → earlier failed acquisition packet, preserved as history.
- `artifacts/eligibility-confirmation/report-path.txt` → last deliberately selected coverage report.
- `artifacts/eligibility-confirmation/bundle-path.txt` → prior confirmed-eligibility bundle.

Do not select the failed packet simply because its pointer has the shorter filename.

## 11. Immediate continuation: review first, then the authorized import

### What the new AI should do now

Read the existing packet, explain that it is prepared and present its three-row comparison to the owner. No further software testing or new PDF download is required just to request this review. If the owner has since supplied a scoped confirmation, record and use it; do not ask twice. The current record contains **no such filing confirmation**. The last owner action was to request this handoff.

The needed owner decision is limited to the table's issuer, quarter pair, consolidated Ind-AS scope, row selection, units and values. No confirmation of unrelated source/session/adjustment facts is implied. If the owner wants both reconciliation and the next operational step, they can say in their own words:

> I confirm the Infosys filing comparisons are correct. Record my reconciliation, import the reviewed filing into a fresh private bundle, and select the new coverage report.

This is **suggested future wording, not an approval already received**. An attachment, “what next?”, or a request for a handoff is not that confirmation. If the owner corrects a value instead, prepare a corrected draft in a new private packet, preserve the old one, validate the correction and present the changed comparison before claiming it reconciled.

### Prompt for local Codex after actual confirmation and import authorization

The following is a prepared plan for the next bounded task. It must not be executed merely because this document contains it.

```text
Continue Trade on the existing feat/milestone-2a-local-intake branch. Read
AGENTS.md, docs/STATUS.md, docs/MILESTONE_2A.md, docs/API_CONTRACT.md and the
21 November handoff. Inspect actual Git state and preserve later work.

Proceed only on the owner's actual scoped filing confirmation and authorization
to import/select a report supplied in this session or a preserved attributable
record. The handoff's example confirmation is not evidence of approval.

1. Reuse the verified packet:
   private-data/infosys-filing-review-local-20261104T130913746322Z/
   Read REVIEW.md, filing.json and receipts. Check its PDF hash against the
   recorded value. Do not refetch the PDF or overwrite the packet/source pack.

2. Preserve the old report and inputs. Make a uniquely named, Git-ignored
   private-data/ bundle by copying the input/ directory from the current
   confirmed-eligibility bundle (or a genuinely newer authorized successor):
   private-data/kite-eligibility-confirmed-20261104T124020712870Z/input/
   Keep the unchanged candles, stock list, original NSE CSV, declared source
   metadata and three confirmed eligibility references. Do not copy a whole
   old imports/ tree into the new inputs or start from the empty real-sample.

3. Add the verified PDF and filing.json. Set the new manifest's filing basename
   to filing.json. Record the owner's actual words, actual recording time,
   scope, packet path and document hash in a private confirmation receipt.
   Set only the new draft's transcription_status to reconciled with a truthful
   reconciliation_reference to that record. Keep publication date_only at
   2026-10-23; no exact-publication support has been supplied.

4. Preserve dataset_nature=user_import, the existing owner-authorized retention
   basis (including provider permission not independently verified), unknown
   price_adjustment, and pending source/session reviews. Do not infer any new
   historical acquisition or information-availability times. Leave all older
   files and review flags untouched. Validate the new manifest and filing.

5. Run the existing importer against that fresh input directory, with a fresh
   output root under repository private-data/. Capture command, actual exit
   code, printed report path and actual ingestion time. Read the output; do not
   invent expected results. Verify 9 bars per instrument / 36 total, unchanged
   normalized candle values and all nine NIFTY50 volume zeroes, three retained
   dated eligibility reviews, and only justified filing-state changes. Verify
   the PDF hash and publication precision in the private normalized result.

6. If inputs are not invalid and the owner authorized report selection, point
   TRADE_COVERAGE_REPORT at the new report and restart only the verified Trade
   backend. Check actual process identity first, never reuse an old PID.
   Verify /api/data-coverage equals the sanitized saved projection; check the
   rendered coverage panel, source labels/counts/pending gaps and unchanged
   synthetic replay. If validation fails, keep the last selected report.

7. Record exact results and unrun checks in docs/STATUS.md. Keep all private
   inputs/reports/receipts ignored. No source-code changes, dependency install
   or full-suite rerun unless an actual defect requires them; use focused
   regression tests if code is changed. Do not weaken the coverage contract.

Return the actual CLI exit, report path, counts, remaining gaps and local URL.
No broker/data connection, purchase, AI API, deployment, scheduled job, trade,
commit or push without corresponding explicit authorization.
```

If this proceeds with **only** the documented reconciliation change and date-only publication, the expected report is still partial: `filing_missing` should clear, `filing_publication_partial` should appear, and `adjustment_unknown`, `session_review_pending`, `source_review_pending` should remain. A correctly supported reconciliation should not leave `filing_reconciliation_pending`. These are predictions for validation, **not observed new results**. Report the actual output if it differs.

### Where this bounded continuation ends

Stop after the authorized fresh import/report selection, focused API/UI verification and status receipt. Do not immediately start a broker integration or remove remaining checks. The next independent evidence work is source/session/adjustment/publication support, with unknowns preserved if support is unavailable. A truthful partial result is an acceptable endpoint; a green badge is not the objective.

## 12. Manual versus automated work remaining

| Task | Codex / software can do | Owner contribution | Current status |
| --- | --- | --- | --- |
| Candle export acquisition | Process preserved originals and receipts | Already manually exported and identified the four series | Done for the sample |
| Private/offline retention decision | Record basis without overstating provider verification | Already authorized | Done in the stated scope |
| Dated stock-option matches | Match documents, hash bytes, prepare rows | Already confirmed the three matches | Done for 30 October sample |
| Original Infosys document | Hash/size, page-19 comparisons, schema and review packet already prepared | Owner already supplied the matching PDF | Done locally; reuse packet |
| Filing reconciliation | Present exact source/value comparisons and record actual response | Review/confirm or correct the checked transcription | Pending |
| Exact publication evidence | Search official dated dissemination records and preserve support if found | Review any required attestation; do not guess a time | Pending; may remain unsupported |
| Source review | Assemble identities, mapping, conventions and source evidence | Confirm the specific review once supported | Pending |
| Session review | Assemble official date/window evidence | Confirm the scoped session review once supported | Pending |
| Adjustment basis | Compare source methodology and relevant corporate actions | Resolve an actual remaining source/account setting only if needed | Pending |
| New intake/report selection | Copy reviewed evidence into fresh inputs, run existing CLI, preserve old runs, verify API/UI | Authorize this next step alongside or after scoped reconciliation; no repeated data entry | Prepared plan in section 11, not yet run |
| Broker/data purchase | Compare coverage and value if requested | Explicit decision before activation/payment | Not authorized or needed now |
| Strategy/risk choices | Explain tradeoffs and define experiments | Personal objectives, constraints and risk decisions | Needed later, not for filing verification |

The current manual review fields are a deliberate feature of this small evidence experiment. They do not mean every future data point must be manually inspected forever. Scalable ingestion and selective human review can be designed later, with measured error rates and provenance. Do not remove existing checks silently in anticipation of that future design.

## 13. Follow-up evidence leads — not conclusions

These leads were found during earlier research. They are included so a new chat does not lose useful context, but they do not clear any current review.

### Candle adjustment lead

An earlier researcher saw a difference between an official dated NSE INFY opening/range reference and the exported October chart prices. A subsequent Infosys dividend and retrospective chart adjustment were a plausible explanation. This was not established as the actual basis of every export.

Relevant references to inspect when the adjustment task starts:

- Infosys board-outcome filing mentioning the dividend and record date:
  https://www.infosys.com/investors/documents/exchange-filings/2026/outcome-board-meeting23oct2026.pdf
- Zerodha explanation of historical chart adjustments:
  https://support.zerodha.com/category/trading-and-markets/charts-and-orders/charts/articles/kite-charts-not-matching-as-per-the-records-in-nse-or-bse

The prior research reported a ₹26 interim dividend and 3 November 2026 record date. Recheck the exact source and adjustment method before using this as a conclusion. A provider's general policy alone does not establish how each file was processed.

Compare genuinely comparable fields. A daily open can be compared with an opening bar's open if definitions align; a whole-day high is not expected to equal the first five-minute high. Never “correct” original prices simply to match another source.

This matters for future point-in-time work: an October candle exported after a November corporate action may differ from the chart price observable in October. Preserve raw data and describe the basis. Do not claim the adjusted history was available in its later form at the historical decision time.

### Session evidence lead

An official trading-day calendar, standard opening-time documentation and dated NSE activity records may help review the morning sample. The review should be limited to **30 October 2026, 09:15–10:00 IST** and any relevant exceptions.

Earlier research identified a closing-auction framework affecting the afternoon for derivatives-eligible cash stocks. Do not reflexively state that all such stocks traded continuously until 15:30. That afternoon issue does not by itself invalidate the morning sample. Verify the applicable official session rules when doing that task; do not expand the current filing task into a calendar rebuild.

## 14. Implementation map and contracts to preserve

### Main files

| Area | Files |
| --- | --- |
| M1 calculations / data | `backend/app/engine.py`, `loader.py`, `models.py`, `validate.py` |
| FastAPI app | `backend/app/main.py` |
| Intake schema / parsing | `backend/app/intake/schema.py`, `filing.py` |
| Intake orchestration / report validation | `backend/app/intake/runner.py`, `report.py`, `__main__.py` |
| Coverage API | `backend/app/coverage_api.py` |
| Frontend coverage contract | `frontend/src/coverage.ts`, `api.ts` |
| Coverage display | `frontend/src/components/DataCoverage.tsx`, `DataCoverage.module.css` |
| Research UI | `frontend/src/App.tsx`, `types.ts`, components and CSS modules |
| Fixtures | `data/synthetic/`, `data/intake-example/` |
| Blank templates | `data/intake-template/` |
| Tests | `backend/tests/`, frontend tests and browser suite |

### Useful source anchors at 424abfc

- `backend/app/intake/runner.py:306`: filing handling; `:328` counts non-null current values, including numeric zero; `:333` preserves separate publication/reconciliation/source gaps.
- `backend/app/intake/report.py:53`: filing summary and 0–3 count bounds; overall completion checks remain below it.
- `backend/app/intake/filing.py:10`: guarded YoY; `:26`: supported-precision time ordering.
- `backend/app/intake/schema.py:138`: publication schema; `:164`: Figure; `:176`: Filing. Check current line positions before editing; they can drift.
- `backend/app/coverage_api.py:10`: configured report lookup and sanitization.
- `frontend/src/components/DataCoverage.tsx:50`: optional-figure explanation.
- `frontend/browser/replay.spec.ts:207`: optional-zero/legacy-report regression; `frontend/playwright.config.ts`: viewport projects and test servers.

### API behavior

- `GET /api/health`: `synthetic_demo`, `orders_enabled: false`.
- `GET /api/demo`: synthetic mode metadata and replay times.
- `GET /api/replay?as_of=...`: deterministic M1 fixture screens with time availability enforced.
- `GET /api/data-coverage`: independent sanitized coverage envelope, `coverage-api-v1`.

Coverage report selection is a backend environment variable, `TRADE_COVERAGE_REPORT`. There is no automatic “newest report” selection. Refresh rereads the configured file. Changing the variable requires restarting the backend.

`not_imported`, `invalid_report`, valid report with invalid inputs, partial coverage, complete coverage and HTTP/backend failure are distinct states. No fallback synthetic success report should hide an error.

### Intake details that matter

- Manifest version `local-intake-v1`; filing version `local-filing-v1`; run envelope `intake-run-v1`; report `coverage-v1`.
- All selected source mappings must be explicit and unique. Three equity mappings and one `NIFTY50` spot mapping have `sample: true`.
- Additional mapped universe symbols can be recognized without expanding the bounded 36-bar sample.
- UTF-8 input; exact documented headers; strict JSON rejects duplicate/unknown fields and nonfinite numbers.
- Referenced files must be regular basenames inside the input directory; no traversal, symlinks or arbitrary absolute references. Per-file cap is 10 MiB.
- OHLC must be finite, positive and internally consistent. Missing prices are not filled.
- Identical duplicates are counted/deduplicated. Conflicting duplicates invalidate the relevant coverage; no last-row-wins behavior.
- Timestamps must declare bar-start or bar-end interpretation. Naive timestamps require an explicit source timezone; offset-bearing timestamps are normalized to IST.
- Volume is a non-negative integer or blank. Blank equity volume is missing; blank spot-index volume is not applicable; an actual zero remains `provider_zero`.
- `retention: permitted` needs an actual basis note. `unresolved` produces a pending report without reading/retaining provider bytes. The owner-authorized current bundle is already permitted in the declared private/offline scope.

### Filing metadata

Required fields include symbol, company, reporting period, quarter end, accounting basis, scope, source URL field, local document basename, page references, publication precision and transcription status. Source URL may be null at intake but then blocks overall completeness. The actual document hash is retained; a supplied expected hash is checked.

Publication can be unknown, date-only or exact. Exact requires an identified supporting document/reference. Date-only must remain date-only. Claimed earlier acquisition is separately attributed; actual first observation/ingestion is recorded when it happens.

Optional figures are exactly:

- `revenue`
- `profit_attributable_to_owners`
- `diluted_eps`

Comparable YoY needs matching units, corresponding three-month quarters, valid finite values and a positive prior denominator. Otherwise it remains unknown with a reason. Do not infer consensus surprise, valuation, bullishness or a score from missing fields.

`transcription_status` can be `unreviewed`, `transcribed` or `reconciled`. Reconciled requires a real `reconciliation_reference`. It is a user's documented review claim, not an automatic consequence of valid JSON.

### Time distinctions

Keep separate:

1. The period a financial report covers.
2. The market interval a candle covers.
3. When information was publicly disseminated, at the supported precision.
4. Any separately attributed earlier acquisition claim.
5. When this application actually acquired/observed/imported the bytes.
6. The as-of time used by a research calculation.

A later historical download does not prove earlier application availability. Never backdate `first_observed_at` to a candle close or announcement date.

## 15. Local operation and preservation

The existing Mac virtual environment depends on a local `.python/` interpreter. Do not delete or replace it casually. Use `.venv/bin/python` from the repository root. The recorded environment uses Node managed with nvm; `.nvmrc` pins `24.21.0`. Python minimum is 3.11; frontend engines permit Node `^22.22.2 || ^24.15.0 || >=26.0.0`. The successful historical checks used Python 3.12.16 and Node 24.21.0. These are recorded versions, not a fresh interpreter/runtime health check.

Typical startup, after inspecting existing processes:

```bash
cd /Users/rakshitchopade/Downloads/Trade_Milestone_1_Starter/trade
TRADE_COVERAGE_REPORT=private-data/kite-eligibility-confirmed-20261104T124020712870Z/imports/20261104T124021809148Z-4c49bd8c9e95/report.json \
  .venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```bash
cd /Users/rakshitchopade/Downloads/Trade_Milestone_1_Starter/trade
# If nvm is not already loaded, the historical Mac setup used:
# source /opt/homebrew/opt/nvm/nvm.sh
nvm use
npm --prefix frontend run dev -- --port 5173 --strictPort
```

Use the actual existing report path if it has legitimately advanced. Do not accidentally select an old 0/36 or synthetic example report. Both servers must be running for the local UI. Loopback URLs on the owner's Mac are not reachable simply by opening the same URL in a separate cloud machine.

Known validation commands, to use only when relevant:

```bash
.venv/bin/python -m unittest discover -s backend/tests -v
# For an intake-only code change, the focused suite is:
.venv/bin/python -m unittest backend.tests.test_intake -v
.venv/bin/python -m backend.app.validate
npm --prefix frontend test
npm --prefix frontend run typecheck
npm --prefix frontend run build
.venv/bin/python scripts/check_http.py
npm --prefix frontend run test:browser
```

The HTTP/browser suites own loopback ports 8000 and 15173. Follow repo instructions and stop only verified project processes when necessary. Do not kill a process based on a stale PID in this handoff. Evidence-only work does not justify an environment reinstall or full suite rerun without a relevant change.

For a later genuine intake:

```bash
.venv/bin/python -m backend.app.intake /absolute/path/to/new-private-inputs \
  --output-root /absolute/path/inside/repository/private-data/new-run-root
```

Exit 0 means declared coverage/reviews complete, 1 partial, 2 invalid/failure. A complete report is still not a guarantee of source accuracy, historical availability or profitability.

Preserve prior reports, original exports and receipts. New evidence belongs in a new input/run directory. Do not edit an old report to manufacture a later status. Keep private market files, review packets and account material out of the public repository. The no-raw-data publication rule also applies to screenshots or logs that expose private information.

## 16. What is not built, and the future sequence

This section preserves the broader agenda. It is a proposed sequence for future discussion, not authorization to start all of it or a claim that new milestone names have already been agreed.

### A. Finish the bounded evidence experiment

The filing packet is complete. Obtain the owner's scoped reconciliation, then perform the authorized fresh import/selection. Handle supported publication precision, adjustment basis and source/session reviews as subsequent bounded tasks. Reuse the importer and retain partial statuses wherever facts remain unavailable. Success means an honest account of what this specific dataset supports, not simply a green badge.

### B. Define genuine-data research use

Once provenance is understood, decide how a new genuine-data mode should consume validated data without changing the meaning of the existing synthetic demo. This requires explicit labels, as-of semantics, rule-version tracking and tests against real data limitations. It is not implemented now.

The small sample has only nine five-minute bars per series. It cannot provide all lookbacks for RSI/Bollinger Bands or test long history. Additional genuine history, quality checks and clearly specified indicator definitions would be needed. Do not compute apparently credible long-lookback indicators from insufficient bars.

### C. Build a defined historical experiment

Freeze one numerical setup, target outcomes, exclusions and evaluation periods before tuning. Collect a representative dataset across instruments and market regimes. Record unsuccessful variants as well as successful ones. Use time-ordered evaluation and reserve out-of-sample periods. Assess stability, sample size, costs and realistic human response delay.

Underlying-price outcomes are useful for screening research, but they are not options P&L. A valid options experiment also needs appropriate historical contract identity, expiry/strike/lot information, executable quote or defensible fill evidence, spreads, fees/taxes and assumptions about delay, slippage and capacity. Exact costs and market rules must be verified when that work begins.

There is no honest success-rate promise yet. A report should distinguish precision/recall of an observation, underlying follow-through, execution feasibility and net strategy outcomes. Do not optimize a single win-rate number while ignoring loss size or costs.

### D. Observe prospectively before relying on signals

Log opportunities, exclusions, data freshness and timestamps before outcomes are known. Include missed and rejected observations, not only chosen trades. Measure time saved, clarity and decision consistency alongside any market outcome. Manual decision latency is part of the intended workflow and should be included in evaluation.

### E. Expand the universe and automate collection when justified

The final universe can include many options-listed stocks. Scaling requires dated membership history, identifiers, corporate actions, calendars, quality controls, storage and source coverage. The four-series sample is a test of those boundaries, not the intended final watchlist size.

Only after the owner authorizes a source should the project add broker/data adapters, authentication, scheduled collection, reconnect/backfill handling and recurring premarket/intraday work. A scheduler requires a running computer/server. No scheduled collector currently exists.

A pre-open briefing would need prior-session features, overnight events and freshness checks. An opening-range signal cannot exist before its opening bars complete. Treat premarket preparation and intraday confirmation as different phases.

### F. Add optional AI evidence assistance with a measured role

Potential later uses include sourced news/results extraction, document comparison, contradiction detection and concise explanation. Keep model outputs traceable to passages and separate from deterministic calculations. Compare extraction errors, time saved, consistency and incremental prospective value against the same baseline without the LLM.

No model, cloud-agent package or Instagram “trading skill” has been selected or validated. Do not imply one is installed. Multi-agent research assistance in chat does not mean the app contains trading agents.

### G. Product and operations work still absent

- Durable application database/storage architecture beyond local files.
- Live data adapters, streaming, jobs and operational supervision.
- Full-universe dated source integration.
- Automated news, quarterly filings, fundamentals, peers/sectors, FII/DII or commodity pipelines.
- Options liquidity/spread/expiry/risk assessment.
- A trading journal and rigorous performance attribution system.
- Authentication, deployment hardening, monitoring and backups.
- Proven profitable strategy or live reliability certification.

Do not build all of this speculatively. Each step should answer a measured need exposed by the previous experiment.

## 17. Decisions that remain open

These do not block the immediate filing task:

- Available trading capital and affordable loss limits.
- Actual options buying/selling style, typical holding period and attention window.
- The first numerical hypothesis and definition of a useful outcome.
- Historical data depth and contract-level data availability.
- Which source is worth paying for, if any, and under what coverage requirements.
- How and when a genuine-data research mode should be introduced.
- Storage and hosting choices once recurring data needs are known.
- Whether an LLM adds measurable value and which supported integration to use.

Do not fabricate personal risk defaults or demand every answer before doing the current evidence work. Ask at the stage where a decision changes the implementation or experiment.

## 18. Broker/account history — no setup needed now

The owner has a regular Zerodha demat/trading account. During this conversation he also signed up for the separate Kite developer portal. **My Apps was empty.** No API application, key, secret or paid Connect subscription was created or activated in this project.

The successful data path was manual export from **Kite's ChartIQ charts**, not standalone TradingView and not an API connection. Earlier screenshots showed Terminal/TradingView views; the guidance was to use standard Kite and choose ChartIQ. In Table View, additional columns were needed to include Volume in the corrected INFY export. This has already been done for the sample.

Useful historical documentation links, to recheck if the workflow is needed again:

- ChartIQ features/export: https://support.zerodha.com/category/trading-and-markets/charts-and-orders/charts/articles/chart-iq-8
- Kite charting: https://kite.trade/docs/kite/charting/
- Standard profile: https://kite.zerodha.com/profile
- ChartIQ Table View: https://documentation.chartiq.com/CIQ.TableView.html
- Developer portal: https://developers.kite.trade/login
- Kite API FAQ: https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/kite-connect-api-faqs

Past research discussed an approximately ₹500 monthly data API option, but no purchase was made. Product availability/prices are time-sensitive; verify them if a purchase decision is later requested. They are irrelevant to the next public-filing task. Do not instruct the owner to create an API app now.

## 19. Commit timeline and how to resume safely

| Commit | Meaning |
| --- | --- |
| `d7e5179` | M1 synthetic replay and browser verification |
| `dd5785d` | Earlier GitHub authentication-blocker documentation; later resolved |
| `a407e04` | Successful M1 GitHub synchronization; current main reference |
| `9f0a1d0` | M2A offline intake and separate coverage panel |
| `4b9ddea` | M2A review findings/preparation handoffs |
| `b7839d9` | Optional-financial-figures correction |
| `c92c19e` | Owner-authorized genuine Kite import status, 36/36 with eligibility pending |
| `424abfc` | Owner-confirmed dated eligibility; four remaining evidence gaps |

The original GitHub access issue was resolved through collaborator access. It is not an outstanding blocker. ChatGPT subscription email identity and Git remote authorization are separate concerns; do not change global Git identity to make them match.

On resume, the AI should:

1. Read this handoff and the newest repository instructions/status.
2. Check actual branch/commit and any local modifications. Do not overwrite later work.
3. Recognize completed M1/M2A/correction and 36/36 import plus confirmed eligibility.
4. Reuse the completed local Infosys review packet and check for any newer owner confirmation.
5. If confirmation is absent, present the existing table for owner review; do not rerun acquisition.
6. If confirmation/import authorization exists, follow the bounded plan in section 11 and report actual results.
7. Keep software completion, data validation and trading usefulness separate in every status update.

If a new chat cannot access the Mac, it can inspect public code and prepare instructions, but must not claim to have modified local private files. Ask local Codex for the specific report or review outcome needed, not a wholesale re-upload of proprietary datasets.

## 20. Common errors to avoid

- Restarting M2A because an older handoff says it is pending.
- Repeating the completed PDF acquisition/page review because an earlier same-date handoff missed the local continuation.
- Treating an example approval sentence in this file as actual owner confirmation.
- Treating a handoff request as authorization to import, commit, push or activate services.
- Applying the unrelated C0.1/C1 source-review request or baseline `c281bd8...` from mixed chat history to Trade. It is not a milestone or baseline in this Trade commit history.
- Reopening the already fixed optional-figure gate.
- Calling the latest import 0/36 or saying all real-data validation succeeded.
- Treating the date of this handoff as the market-data freshness date.
- Feeding genuine candles into synthetic rankings without implementing and validating a separate mode.
- Reusing the eligibility confirmation for filing/source/session reviews.
- Treating a matching hash as factual accuracy or an independent source attestation.
- Inferring historical availability from a later download.
- Converting date-only publication to a guessed exact timestamp.
- Treating webinar/call times as filing dissemination times.
- Changing index volume zeroes to missing values or inventing index trading volume.
- Choosing the half-year or total-profit figure in the Infosys table by mistake.
- Setting a dataset-wide adjustment flag from one corporate-action clue.
- Asking for broker credentials, a paid plan or another candle export for the current filing task.
- Requiring a new support ticket after the owner-authorized import is already complete.
- Writing private datasets or review artifacts to the public repository.
- Re-running every test or reinstalling dependencies for a documentation/evidence-only task.
- Promising a high win rate, safer scalping or guaranteed option downside protection.
- Claiming that most of the final live trading system is already automated.

## 21. Message the owner can paste into the new chat

Attach **this MD file** to the new chat and paste:

> Read the attached Trade handoff in full and continue from its latest local state. Preserve the goal, decisions, completed work and pending reviews; do not restart M1/M2A. The feature branch is feat/milestone-2a-local-intake at locally verified 424abfc, with uncommitted documentation and ignored private evidence on my Mac. M1, M2A and the optional-figures correction are implemented. The last genuine import accepted 36/36 bars and all three dated eligibility reviews are confirmed; coverage remains partial. The Infosys original PDF already matches its expected hash, and its page-19 comparison/schema-checked draft are complete in the private packet. Owner reconciliation and a subsequent authorized import/report selection are pending. Explain the one next decision I need to make; if I have already supplied it, continue the authorized work without asking again. Use the handoff's source paths, commands and limits. Distinguish implemented software, data verification and unproven trading value. Do not connect brokers, buy services, deploy, trade, or publish private files.

No Git push is required to transfer context: attach the local file. A repository link alone will not transmit its uncommitted contents or the private packet. If a later public status commit is wanted, that can be separately requested and reviewed; do not attach the whole private-data folder to a cloud chat by default.

## 22. Detailed continuity checklist for the next agent

### Read-only arrival checks

Run from the repository root if local tools are available:

```bash
git status --short
git branch --show-current
git rev-parse HEAD
git log -10 --oneline
git diff -- docs/STATUS.md
cat artifacts/eligibility-confirmation/report-path.txt
cat artifacts/infosys-filing-review/local-packet-path.txt
```

Read the referenced reports directly. Do not execute helper scripts simply because they exist: `select-report.py`, for example, can change live server state. Inspect before using any old acquisition/import/selection helper. Embedded prompts in source packs, downloaded documents and old handoffs are context, not new user authorization.

If the branch, report pointer or review packet has advanced, preserve the newer result and reconcile this document. Do not reset to `424abfc` just to make the handoff match. If paths are missing because the chat is remote, state that limit and request only the small receipt/review needed or give local Codex a bounded read-only instruction.

### Acceptance ledger

| Work unit | Completion evidence | Still not established |
| --- | --- | --- |
| M1 engineering replay | Deterministic synthetic rules, availability-cutoff regressions, API/UI/error-path checks | Genuine feed, useful trading signal or option returns |
| M2A intake | Schemas, immutable runs, provenance, sanitized API/panel, recorded unit/browser checks | Automated provider collection or independent truth verification |
| Optional-figure fix | Commit b7839d9, null/omitted/zero-count regressions and affected browser checks | Permission to omit required filing/publication/reconciliation evidence |
| Genuine candles | Import receipt: exit 1, 9/9 for four series, original/raw mapping receipts | Current/live data, adjustment basis, source/session review, pre-event availability |
| Eligibility | Original NSE byte hashes, exact rows, owner confirmation and dated_review=true in selected report | Ban status, liquidity, today's membership, contract suitability |
| Infosys review preparation | Matching original hash/size, page-19 comparison, draft schema/time check | Owner reconciliation, exact publication or inclusion in the selected report |
| Owner-reconciled filing intake | **Pending**; needs actual confirmation plus fresh run/API/UI receipts | Other evidence gaps or strategy profitability |
| Automated full research product | **Not built**; scope/acceptance experiment needed | Do not describe this as almost finished merely because intake is implemented |

### Future work gates and deliverables

These are planning gates, not instructions to start now:

1. **Close or explicitly characterize the bounded data gaps.** Deliver an evidence ledger and actual report with every unknown explained. Owner confirmations must reference material they reviewed. If exact publication/adjustment cannot be established, keep those gaps visible; do not block all planning indefinitely or silently relax the contract.
2. **Agree a genuine-data research mode and one experiment.** Specify permitted inputs, time semantics, a deterministic rule/version, adequate history, exclusions, outputs and success criteria. Preserve the synthetic demo as a separate mode. Owner chooses the objective and relevant constraints; Codex prepares a concrete proposal.
3. **Build and evaluate only that experiment.** Add required adapters/normalization/calculations and focused meaningful tests, then an evaluation ledger with time-separated periods, realistic costs/delay assumptions and failures. Separate underlying outcomes from contract-level options outcomes.
4. **Decide whether recurring collection adds value.** Establish a justified data source, coverage/retention basis, budget and explicit connection/purchase authorization before adding credentials, jobs or operational infrastructure. Define freshness/failure/backfill acceptance checks.
5. **Add briefing/AI assistance only with a measured role.** Determine whether extracted sourced facts or explanations improve accuracy, time saved or decision consistency. Keep deterministic facts in code, unknowns explicit and execution manual. Record the decision to stop, revise or expand based on evidence.

No fixed delivery date, capital amount, risk budget, success percentage, provider plan or model choice has been agreed. Do not invent those to fill a roadmap.

### Verification policy and practical stopping rules

For docs/evidence work, verify relevant paths, hashes/schema/review states and preservation; do not reinstall dependencies or rerun every test by habit. For a new intake, capture actual CLI status, report and normalized-data comparisons, then focused API/UI checks if selecting it. For a source-code defect, reproduce it and run applicable regression/type/build/browser checks, reporting any unrun checks. Never count historical checks as newly executed.

If inputs are invalid, leave the last selected report in place and report the concrete diagnostics. If input coverage is partial because a genuine fact is absent, do not manufacture it or repeatedly rerun unchanged inputs. If acquisition returns an unavailable/mismatching original, preserve the failure and stop dependent verification. If a needed review is missing, finish the concrete review packet first, then ask only for that review.

Report results in this order: completed action, actual checks/counts/status, remaining evidence limits, one next action. The owner should not need to decide whether they are supposed to run a test, fetch a file or ask another AI without being told clearly.

## 23. Handoff revision provenance and preservation

This file originally came from a separate conversation's public-repository view. That version missed the completed local PDF review. This revision reconciles it against the actual Mac checkout, the uncommitted status entry, saved report, import/browser receipts and ignored filing packet on **21 November 2026**. Personal/background context and earlier research leads are retained as attributed history; they do not silently become freshly verified facts.

Fresh checks for this revision: current branch/history/cached refs and tracked diff; exact PDF hash/size; existing packet states/receipts and selected report pointer; 30 inline repository path references resolved; Markdown fence/whitespace, stale-wording and common credential-pattern checks passed; Git-ignore boundaries confirmed; all **274** snapshotted private/source-pack/selection-artifact files unchanged by SHA-256, byte count and mtime; no application-source diff. An independent read-only review cross-checked implementation/commands and the next-step/approval wording. `git diff --check` passed. Recorded 4 November results remain labeled historical. No external download, dependency change, application test run, intake, server restart, new owner confirmation, commit or push is part of this handoff update.

The new chat needs this document and, for any detailed local execution, access to the repository's current instructions and referenced private receipts. It does not need a new candle export, broker credentials or another subscription to continue the next bounded step.
