# How to continue the trading research

The aim is to spend less time finding worthwhile charts and learn whether a rule improves decisions over many sessions. The owner makes every trade manually. A useful watchlist can save time even if it has no demonstrated trading advantage. Measure those outcomes separately.

## When a new chat starts

1. Follow [AGENTS.md](../AGENTS.md) and read its required project documents. Inspect `git status -sb` before edits. Read the newest [project status](../docs/STATUS.md) and the **last** checkpoint in the [research log](RESEARCH_LOG.md). Compare the two with the relevant implementation and permitted evidence. A previous chat's claim that a process was running is dated.
2. For a strategy review, read [strategy status](STRATEGY_STATUS.md) and the [specific protocol](RESEARCH_PLAN.md). The [Trade ideas build plan](../docs/AI_TRADE_IDEAS_PLAN.md) describes engineering phases. A feature's presence does not qualify its strategy. Preserve old rule versions and previous decisions.
3. Identify the question, study ID, rule version, evidence type, last verified cutoff in IST, unresolved items and next action. If the owner says “next” in a research session, continue that action within the existing authorization. If an input is unavailable, record the gap and do the independent checks that remain possible.
4. Starting a chat loads instructions only. Never infer permission to start a scanner, schedule a job, spend money, connect an account, send market data to a model or place an order. Keep any existing authorized scanner running through its normal cutoff unless the owner asks otherwise.

**If another assistant cannot read the repo automatically**, give it this file, the latest sanitized log entry and the linked protocol. A useful prompt is “Resume the latest research checkpoint. Verify the evidence, reconstruct the original decision before revealing the outcome, and tell me what changed, what is still unknown and what should happen next.”

## Choose the right evidence

| Available evidence | What to do |
|---|---|
| [Live moves & news](http://127.0.0.1:8000/desk#moves) or [Chart shortlist](http://127.0.0.1:8000/desk#charts) | Check the price cutoff, publication time, coverage and news check separately. `session_only` means the current display lives in memory. It cannot be pinned or used to reconstruct a past signal after shutdown. The normal viewer stops by 15:30 IST. |
| [Paper tests](http://127.0.0.1:8000/desk#strategies/paper) | Read the report date, protocol and cohort first. Forward, replay and historical samples have different evidence. A visible report can be old. The session viewer does not run the paper worker. |
| [Historical replay](http://127.0.0.1:8000/history) | On permitted data, inspect the dated shortlist and write the decision before revealing later bars. Earlier examined dates remain exploratory even when a new assistant has never seen them. |
| [Quarterly results](http://127.0.0.1:8000/desk#earnings) | Separate meeting dates, actual releases, first receipt and later corrections. An empty list with incomplete checks means unknown. [Prior trend study](TREND_COMPARISON.md) describes first-session closes only. |
| Synthetic fixtures | Test calculations, timing, failure handling and replay. Label every result synthetic and keep it out of market totals. |
| Owner's actual trades, if voluntarily provided | Keep records private and separate from all simulated results. Reconcile the actual instrument, timestamps, fills, fees and deviations from the original plan. A selected trade cannot represent every candidate the desk showed. |

Check [Kite usage and the support draft](KITE_ACCESS.md) before research involving broker data. While permissions remain unresolved, keep Kite-fed archiving, hypothetical scoring and external analysis off. Do not copy a live session into a journal, run a legacy collector to fill a gap or assume a paid subscription grants research rights. Use independent data with appropriate rights for any real study.

## Reconstruct a decision before judging it

For a permitted study, work in this order. Preserve the original record. A correction gets a new timestamp and a reference to the superseded finding.

1. **Register before outcomes.** Write down a single testable question, rule and code version, planned dates, eligible universe, exclusions, comparison, review budget, delay, entry, exit, costs, primary measure, missing-data policy and decision threshold. Mark dates already examined. Freeze all variants being compared. Log later ideas as future tests.
2. **Rebuild the observation.** Use the exact original source, revision, rule, roster and IST timestamp. Require both candle end and availability at or before the decision. Use dated stock-options eligibility, corporate actions, original sector peers excluding the stock and the matching benchmark window. Use only completed higher timeframes. An unavailable required input stays unknown.
3. **Record the alternatives.** What made this chart stand out? Was price approaching a prior level, continuing a trend or pulling back? Compare the same move with its own earlier history, sector and Nifty where available. Record what would contradict the preferred explanation. Separate a specific catalyst, routine news, no match in checked sources and failed coverage. A late headline can explain a surprise only in a later note. Missing expectations leave earnings surprise unknown.
4. **Freeze the decision.** Preserve every original candidate, rank, selection or skip, evidence, invalidation condition and actual commitment time. Keep the original peers and control names. For the existing paper ledgers, forward status requires `registered <= published <= frozen < entry`. Anything committed too late belongs in replay. No original record means the original decision is unverifiable. Never recreate it from the winning chart.
5. **Reveal and reconcile.** Reconstruct the selection from frozen inputs before looking ahead. Compare it with the recorded decision. Investigate any mismatch before scoring. Reveal outcomes only when the protocol allows it. Use the planned outcome window for every original name. Separate valid waits, unfilled entries, incomplete coverage, pending observations and scored outcomes. Apply the registered fill and cost rules. Never replace a missed day with a convenient one.
6. **Explain what went well or poorly.** Distinguish an input outage, a ranking mistake, an incorrect direction, execution delay, costs and normal variability. After unblinding, review the earliest example of a winner, a loser and a skipped name where available. Give the same scrutiny to good results. Leave the cause unknown when evidence cannot distinguish explanations.

Example of a timing error — a scan describing the first 15 minutes that arrived at 09:44 cannot substantiate a 09:31 decision. The earlier candle timestamp tells us when the price moved. The receipt tells us when the desk could use it.

## What “getting better” means

- **Every authorized session** — check freshness, eligible and measured counts, missing peers, feed failures, missed windows and duplicates. Track review minutes, charts opened, useful charts identified before reveal and missed setups under a fixed review budget. An unobserved day is missing. A verified day with no qualifying name can be a valid wait.
- **At the close or next review** — reconcile only observations due under the protocol. Preserve immutable decisions, append permitted outcomes once and carry pending observations forward. Keep the new batch and cumulative counts separate. In a blinded study report progress and coverage only until the protocol allows performance disclosure.
- **Weekly** — audit exclusions, late inputs, dependence on particular days, stocks and sectors, and whether the ranking saved attention. After unblinding, report per-opportunity and per-active results, equal-day results, after-cost comparison with the baseline, uncertainty, worst day and sensitivity to removing the best day. Record sample size in sessions as well as signals. Missing metrics stay unknown.
- **At the registered decision date** — compare like with like. A filter can look better by making fewer selections. Compare with the same number of random picks on the same days and the unfiltered rule. Show the outcome of skipped names. Keep near-identical, overlapping stock moves together when estimating uncertainty. Record failures as well as promising findings.

Ten new outcomes join only their matching version and cohort. Recompute using the protocol's unit of analysis and weights. Never average two batch means equally by default. Ten correlated observations on one morning are one session in a day-weighted study. An unusual batch can trigger a data audit or a new hypothesis. It cannot retrospectively change the rule. Treat any tuned version as exploratory until it repeats on untouched dates.

## Current candidate for a future forward study

The [sector pullback protocol](RESEARCH_PLAN.md#one-new-hypothesis) asks whether a stock starting to reverse against its sector continues to reverse. Its ledger currently accepts **synthetic inputs only**. The following rules apply only to this pilot.

- Before the first open, register 60 consecutive regular dates using a verified calendar. Freeze up to five names, one per sector, from 09:25 to before 09:30. Confirm from 09:30 through 09:34:00 with the same peers. The stock must turn and its signed gap narrow without crossing zero. Peer catch-up alone is insufficient.
- Compare the 09:35 open through the 10:05 close. Require all six bars for every original pick, including skips, by 10:10. Missing evidence for one original pick invalidates that day's comparison. No measurable peer group is unavailable. Keep five equal slots per day. Only verified unused slots earn zero.
- Keep performance hidden while any planned date is pending. Fewer than 54 complete sessions or 20 with a genuine choice (some but not all names confirmed) is inconclusive. Apply the [evaluator](../backend/app/pullback_evaluation.py) at 10 basis points total round-trip cost. The 5 basis point case is a sensitivity check.
- The rule must beat cash, reversing every original pick and reversing the same count at random. Each paired mean must stay positive after removing its own strongest day. A failed mean check fails the pilot. If any primary 95% interval from resampling whole weeks has a lower bound at or below zero after those checks pass, the result is inconclusive. The strongest outcome is **replication required** on new dates with identical rules.

Keep the observation list unchanged until independent evidence supports a separate review. Stock movement, option execution and personal profit are separate questions. An options study additionally needs a preselected contract, expiry, strike, lot size, timestamped executable quotes and size, delay, slippage and charges. Keep index studies separate. A pass never authorizes order execution.

## Leave a usable handoff

For each substantive research review append one sanitized entry to [RESEARCH_LOG.md](RESEARCH_LOG.md) using its template. Record commands, checks and limitations in [STATUS.md](../docs/STATUS.md) for repository work. Store only permitted detailed records locally under ignored `private-data/` with a stable study identifier. Never commit trade exports, broker data, credentials, personal risk limits or raw private observations. Repeated checks of unchanged facts must not increase the sample.

End with a plain-language answer to four questions. What did we know at the time? What happened later? How did it compare with doing less or doing nothing? What is the next decision and what evidence would change it?
