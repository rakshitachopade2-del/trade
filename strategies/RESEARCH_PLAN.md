# What would make an opening move worth studying?

**16 December 2026 · India Standard Time · Private research**

Keep the early movers list for finding charts. Leave the ranking alone. The existing results do not justify promoting an indicator or risking money on a rule. Test one new question on unseen sessions after resolving data permissions. This desk has no role in order execution.

The [combined opening assessment](COMBINED_ASSESSMENT.md) is a separate synthetic exercise. It illustrates how the original peer comparison, price levels, history, news and market context can disagree. Its experimental conditions leave the registered pullback protocol below unchanged.

## What the current results say

Open [Strategy research → Paper tests](http://127.0.0.1:8000/desk#strategies/paper). Select **Historical sample**, a time window, then **Do indicators improve the same level shortlist?** The first table ranks each method independently and can substitute another name. The expandable table fixes every support or resistance pick and its timestamp. No substitutions.

The [historical study](OPENING_RESEARCH.md) reused four non-contiguous periods from December 2025 through March 2026. It covered 65 selected sessions and at most 12 shares. There were 6,457 scored method observations, 4,233 unique stock and entry-time pairs and only 1,959 distinct entry times. Sectors were unavailable. Counting overlapping stocks, times or strategies as independent trials would overstate the evidence. All 20 populated method and time combinations had a negative mean after a modeled total cost of 0.05%. Neither of the two opposite-direction controls that was positive at that cost stayed positive at 0.10%.

### Did the filter help choose names or just reduce exposure?

The table uses 30-minute signed **underlying share** returns in percent. One basis point (bp) is 0.01 percentage point. Costs are illustrative round trips. **Kept** averages only the picks that passed. **Random** gives the exact expected average for the same number chosen uniformly among that day's scored level picks in that window. Nothing was randomly simulated. For each day multiply the day's unfiltered net mean by the number kept that day, sum across days and divide by total kept. A day with none kept contributes no weight to this comparison. An empty selection has no per-pick mean.

| Candle closes | Filter | Kept / scored | Kept at 5 bp | Random at 5 bp | Kept at 10 bp |
|---|---|---:|---:|---:|---:|
| 09:20–09:30 | RSI | 82 / 278 | −0.0056% | −0.0673% | −0.0556% |
| | Bands | 124 / 278 | −0.0544% | −0.0679% | −0.1044% |
| | Both | 70 / 278 | −0.0146% | −0.0625% | −0.0646% |
| 09:35–10:00 | RSI | 86 / 320 | −0.1478% | −0.1005% | −0.1978% |
| | Bands | 71 / 320 | −0.1221% | −0.0619% | −0.1721% |
| | Both | 44 / 320 | −0.1058% | −0.0724% | −0.1558% |
| After 10:00 | RSI | 141 / 530 | −0.0652% | −0.0580% | −0.1152% |
| | Bands | 95 / 530 | −0.0479% | −0.0657% | −0.0979% |
| | Both | 50 / 530 | −0.0179% | −0.0567% | −0.0679% |

For example, taking all 320 signals in the middle window averaged −0.0770% at 5 bp. Requiring RSI looked better at −0.0397% **per original opportunity** because 234 skips counted as zero. Its 86 actual selections averaged −0.1478%. Even the same-day random reference did better. In contrast the opening RSI selections did better than that reference and still lost on average. Neither result establishes an edge. This comparison controls selection count by day and window. It does not control for exact minute, direction, volatility or sector. It was devised after reviewing these dates.

Reproduce the table offline with the verified private archive and the command below. The historical ledger and score files are unchanged. The comparison uses `retrospective-screen-archive-v1`, `matched-level-confirmations-v1` and `same-day-random-levels-v1`. Live and replay samples use separate inputs. No price series is included here.

```sh
.venv/bin/python -B - <<'PY'
from backend.app.screen_archive import summary_for_desk
report = summary_for_desk()
if not report:
    raise SystemExit("No verified private archive")
for period in report["periods"]:
    for row in period["level_filters"]:
        n, k = row["scored"], row["active"]
        means = [row[f"mean_net_{bp}bp_pct"] * n / k if k else None for bp in (5, 10)]
        print(period["period"], row["id"], k, n, means[0], row["same_day_random_5bp_pct"], means[1])
PY
```

## One new hypothesis

**After a stock separates from its sector, does an initial partial reversal predict more reversal?** Waiting might miss the whole move. We deliberately exclude that first pullback from the outcome.

The [offline selector](../backend/app/sector_pullback.py) implements the first two steps as `opening-sector-pullback-v1`. The [offline evaluator](../backend/app/pullback_evaluation.py) implements steps 3–5 as `opening-sector-pullback-study-v1`. Both have only been exercised with **synthetic inputs**. The [local experiment record](#checking-the-saved-experiment) stores the synthetic exercise separately. No live provider or schedule is connected to this pilot. The current sector screens simply follow or oppose a large gap and remain distinct.

1. **09:25 to before 09:30.** At the actual publication and commitment time use the first two completed five-minute candles. A future input adapter must verify a complete regular-session universe, dated stock-option listings, sector membership, ex-dates, evidence sources and receipts. Exclude benchmarks, unknown sectors and ex-date stocks. Use the stock's since-open percentage return less the equal-weight mean of at least three other eligible stocks in its broad sector. Require an absolute gap of at least 1 percentage point and a stock return in the same direction as its gap. Rank by absolute gap, break ties alphabetically, keep one per sector and at most five overall. Freeze the names, peers, inputs and time. Never refill.
2. **09:30 through 09:34:00.** On the third completed candle require the stock itself to turn against its earlier move. Its gap must also shrink strictly and stay on the same side of zero, using the original peers and opens. If peers merely catch up, skip it. A late snapshot, changed earlier candle, missing frozen peer or incomplete evidence invalidates the comparison. No retrospective repair. Later headlines can explain surprises but cannot retroactively delete a loser.
3. **Offline scoring, inactive on real data.** After data approval, register the rules and record real commitments before observing outcomes. Fix 09:35 open through 10:05 close for every comparison, with at least 60 seconds after final publication. Require six consecutive completed bars with verified availability and positive volume. Report missing outcomes separately. Never treat missing as a valid skip. Use 10 bp total cost as primary and 5 bp as sensitivity. Use only returns on the underlying.
4. **Compare fairly.** Give each session five equal slots. A valid empty slot or skipped name earns zero. Compare reversing the confirmed names with staying flat, reversing every original candidate, randomly reversing the same count that day, and following the confirmed names. With n candidates and k confirmations, the random expected total equals k/n times the total net reversal return across all n, or zero when n is zero. Divide each total by five and weight sessions equally. Also check whether matching the count of risers and fallers changes the conclusion.
5. **Decision gate.** Record the first 60 consecutive regular sessions after registration including outages, with no cherry-picking or mid-run retuning. Require at least 54 complete sessions and 20 days with a real choice (0 < k < n). Below either threshold the pilot is inconclusive. Report daily paired differences, worst day, coverage, and uncertainty using whole trading weeks as resampling blocks. Require a positive mean at 10 bp and improvement over random and unfiltered reversals, each surviving removal of its strongest day. Passing earns an unchanged replication on new dates. An uncertain or non-replicating result stays experimental. These are research thresholds. Passing does not establish statistical reliability.

## How to check the evaluator

Run this from the repository root. It needs no sign-in, external data, scheduled job or AI. The script prints to the terminal and leaves the dashboard and database unchanged.

```sh
.venv/bin/python -B -m backend.app.pullback_demo
```

**Synthetic software tests only.** All dates, prices, eight shares, two sectors, option eligibility and session calendars in this exercise are fictional. No measured returns on real shares or options are reported.

| Designed scenario | Observed program decision | Meaning |
|---|---|---|
| Ten favorable days | In progress | The other fifty scheduled sessions have yet to elapse. Aggregate performance stays hidden. |
| One exceptional day | Failed | Removing the best day erases the apparent benefit. |
| Consistently adverse outcomes | Failed | The rule fails its primary comparisons. |
| Positive average, uneven weeks | Inconclusive | Plausible week combinations include losses. |
| Consistently favorable outcomes | Replication required | This is the highest possible outcome. It authorizes no live decision. |

### How the study handles an imperfect day

- The evaluation receives all 60 planned dates, registration time and a calendar source. It rejects duplicates, out-of-plan dates and registration at or after the first open. A caller can supply a fictional schedule. For real evidence we still need an independently verified exchange calendar, a complete roster and a durable record made before outcomes. The saved exercise records the real local write time separately from the simulated time. Live use still requires an independent way to establish when a commitment became durable.
- Only the 09:35–10:05 IST window counts. Use the earliest version of each candle that was available by the evaluation time, with a final receipt deadline of 10:10 IST. This gives one extra interval for delivery. Conflicts at the first receipt, malformed bars or changed decisions invalidate the input. The adapter must log a failed session on its original date without choosing a replacement.
- The skipped candidates matter. If even one original name lacks a complete outcome, none of that day's comparisons can be scored. A valid day with comparable stocks and zero qualifying candidates counts as flat. A day without any measurable sector group is unavailable. Incomplete days count against coverage and stay out of return averages. Publish missing dates alongside any completed result. Systematic missing data can still bias the study.
- For every primary comparison at 10 bp, check the average paired difference and remove that comparison's own strongest day. Both must be positive. A separate random benchmark matches the number of positive and negative gaps each day. It helps reveal directional exposure. This and continuation are diagnostics. The 5 bp scenario cannot overrule the primary result.
- Draw 2,000 bootstrap samples of whole ISO calendar weeks with replacement using seed 20261216. Keep days and all comparisons paired within weeks. Divide each sampled total by its number of completed days. If a primary 95% percentile interval includes zero after passing the mean checks, the result remains inconclusive. With few weeks the intervals are exploratory, and no automatic promotion is possible.

## Checking the saved experiment

**Synthetic exercise only.** The local example deliberately has favorable and adverse weeks. The decision was **inconclusive**. That tells us the software recognized uncertainty in fictional inputs. It says nothing about whether the stock strategy earns money.

From the repository root, check the existing study without writing to the database, then inspect a single fictional day.

```sh
.venv/bin/python -B -m backend.app.pullback_ledger verify
.venv/bin/python -B -m backend.app.pullback_ledger verify --session 2026-01-05
```

The example has 182 entries. The first registers the 60 dates, source, versions, settings and code fingerprints. Each date has a frozen shortlist, a confirmation and an outcome. The last entry seals the report. The example session shows two fictional stocks selected at 09:26, one retained at 09:31 and the outcome recorded at 10:06 in the simulated clock. Each line separately reports the Mac's local write time. No real-time prediction is implied.

- The [recording code](../backend/app/pullback_ledger.py) stores one exercise in `private-data/strategies/synthetic-pullback-ledger-v1.sqlite3` and its receipt in `private-data/strategies/synthetic-pullback-ledger-v1.receipt.json`. Both files are local and ignored by Git. The desk's scanner and existing paper-test databases are separate.
- `.venv/bin/python -B -m backend.app.pullback_ledger demo` creates the synthetic example if absent, resumes an interrupted exercise after verifying its saved events or verifies a sealed example unchanged. The current command never opens a real market study. A protocol change needs a new version and file. Preserve the original source version for replay. Even an editorial change to a fingerprinted Python file can block replay.
- The [SQLite journal](../backend/app/experiment_log.py) refuses edits, replacements, deletions and additional writes after sealing. Every entry includes the previous entry's digest in its SHA-256 calculation. Verification checks the chain and reconstructs decisions and outcomes from recorded evidence. Incomplete outcomes stay pending until the deadline. A missed selection or review must close on the registered date with a reason. A later session cannot replace a missed date.
- For a stronger integrity check, keep the original digest independently and supply it with `verify --expected-head` followed by that digest. The adjacent receipt detects changes to the database alone. Someone who controls both files could replace them together. The local clock also cannot independently establish a real pre-outcome commitment. A missing or inconsistent final receipt blocks verification, including an interruption between sealing and saving that receipt. Preserve the files for inspection if verification fails.

## Market conditions at the opening review

[Explore ten opening scenarios](OPENING_CONDITIONS.md) covering directional and choppy markets, range, overnight gaps, peer alignment and individual stock moves. The new study is a separate synthetic diagnostic. It leaves the original shortlist, sealed study and live ranking unchanged.

[Compare individual stock histories](STOCK_BEHAVIOUR.md) to see how the same move can be unusual for one stock and common for another. The 60-session comparison is synthetic. A separate historical study measures opening gaps and first closes after quarterly filings. A future test should isolate the incremental value of a stock's own history over its sector gap on unseen sessions.

## Future track for Nifty 50 and Bank Nifty

Keep index options separate from the stock pilot. Nifty 50 and Nifty Bank should each have a separate sample and calendar. The first question is how often a large first 15-minute move continues, reverses or stalls over the following 30 minutes. Define “large” using earlier sessions for that index, then compare equal observation windows. Record both the typical move and the largest adverse movement along the way. Do not assume one index is always more volatile.

For a later premium study, choose strike and expiry before the move, compare the bid and ask actually available after the decision delay, and report results by time to expiry. Check the dated [NSE contract specifications](https://www.nseindia.com/static/products-services/equity-derivatives-contract-specifications) for each index. An index chart alone does not establish an option return. [NSE's investor guidance](https://www.nseindia.com/static/invest/be-a-smart-investor) warns that a buyer can lose the entire premium quickly. There are no index signals, contract feeds or option returns in this version.

## Where AI helps

Use a researcher to state the hypothesis and a separate reviewer to try to disprove it. One versioned calculation should settle disagreements. Keep an experiment log including rejected ideas and all attempted variants. Several agents can reuse the same mistaken assumption. Selecting a winner from many alternatives also raises the chance of a false discovery, as discussed in [Harvey, Liu and Zhu on multiple testing](https://www.nber.org/papers/w20592).

A batch of ten new observations adds ten observations to the applicable cohort. It can trigger an immediate data-quality investigation, for instance after a split or a changed price source. It cannot rewrite historical weights, remove past failures or promote a method. A new regime hypothesis gets a separate version and future evaluation. Test stock, sector, earnings and volatility subgroups only after defining their evidence cutoffs and obtaining enough independent dates. Treat sparse groups and missing news as unknown. A second AI chat can critique the protocol without receiving prices, private logs or credentials. Local calculations do not need an AI subscription call per scan.

Read [Kite access and permission questions](KITE_ACCESS.md) before collecting more data for this work.
