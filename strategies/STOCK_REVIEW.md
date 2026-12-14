# Investigating one stock

14 December 2026 · India Standard Time · Rule `chosen-stock-review-v1`

**Start with a name, even if the scanner skipped it.** Open [Stock review on this Mac](http://127.0.0.1:8000/desk#review). Type a name or ticker. For example, “Union Bank” may also bring up City Union Bank. Check the name and choose **UNIONBANK · Union Bank of India**. A click on a stock in Live moves & news opens the same view. You can also follow a review link from a shortlisted chart, watch level, quarterly notice or trade idea.

## How to read the page

1. **Check the time.** Data through is the end of the last five-minute interval in the selected scan. Evidence cutoff is when the scanner had the inputs. Last analysis is when the app calculated this review. Reanalyze reads the latest saved scan. It can show the same market time twice. It starts no collection or AI job. Before the day's first scan you can explicitly replay the last saved session, if available.
2. **Distinguish the two moves.** The longer return begins at the previous regular session's final saved continuous five-minute close. This may differ from an exchange's published close. The shorter return compares the latest close with the one six five-minute intervals earlier. It can be small after a sharp opening move.
3. **Compare like periods.** For each window, the desk removes the chosen stock from the eligible, measurable stocks in its broad sector. At least three others are required. The gap in percentage points is the stock return minus the peer return, computed before rounding. A one-point gap is the minimum for the rolling sector list, which shows up to five stocks. The mean determines rank. Select Median to see how sensitive the comparison is to outliers. Check the peer names and sample size for each window. Nifty is a separate market reference.
4. **Read the reason.** The chart shortlist seeks approaches from inside the previous range. A stock already through the level can be absent. Missing prices or incomplete references also prevent assessment. The review uses the evidence available at the original scan. A later manual rerank or a subsequently discovered announcement may differ.
5. **Challenge the explanation.** Open the sources and check individual feed times and the quarterly window. A scheduled board meeting establishes a date. A published filing may supply new facts. A match alone cannot show that the filing moved the stock. An empty search, especially with partial coverage, leaves the cause unresolved.
6. **Test both ideas.** Switch between Reversal and Continuation. Compare what would support each with what would weaken it. Inspect completed timeframes, Bollinger Bands and RSI as context. The conditions are prompts for observation. The tab produces no entry, target, probability or option valuation.
7. **Save or investigate.** Link to this scan fixes the cutoff for another look on this Mac. It depends on retaining the local data. Question for deeper research prepares a prompt you can copy into another chat. Include your own thesis and intended horizon if relevant. The tab sends nothing to an AI service. A manual lookup creates no paper observation and has no effect on scanner rankings.

## Assessment of Trading Intelligence Kit v1.0

The kit is most useful as a checklist for reasoning about a specific company. The desk already has the stronger foundation for reproducing an observation. It records membership, candle receipts, rules, feed coverage and historical comparisons. The archive's validation report lists 19 arithmetic and two file or schema checks. It supplies no measured performance for its proposed rules. I inspected the files without running the bundled script. The synthetic scenarios and empirical validation plan were not carried out here.

| Kit approach | Decision for the desk |
| --- | --- |
| R1, investigate an unexpected move | Adopted the single-stock workflow, time separation, peer sensitivity check and explicit evidence gaps. The saved feed check is narrower than a fresh investigation across company, industry, court and regulatory sources. |
| R2, challenge a prospective trade | Added competing hypotheses and observations that would weaken them. The kit's example thresholds and reaction bands remain uncalibrated. No assumption that an extreme move must reverse. |
| R3, review an existing position | Deferred. A stock chart alone lacks verified position details, expiry, strike, timestamped bid and ask and execution costs. No positions, quotes or scenarios from the archive were imported. |
| R4, compare alternatives | Added the broad-sector comparison. A tighter business peer set and a direct two-company comparison are separate future studies. |
| R5, audit the decision | A pinned scan can be reviewed later. A separate journal for discretionary ideas would need an original timestamp, thesis, invalidation, horizon, evidence and subsequent outcome. Later corrections should be additive. |

## What I would test next

- **First, investigate the cause.** For a bank, compare the move against similar banks as well as broad financial services. For example, [Nifty PSU Bank](https://www.niftyindices.com/indices/equity/sectoral-indices/nifty-psu-bank) is a candidate source for a public-sector bank grouping. Use constituent snapshots observed by the decision time, remove the company, align close times, and flag sparse samples. A present-day constituent list cannot establish historical membership.
- **Then check materiality.** Look for primary company filings, sector developments, regulator notices and court decisions between the previous session and the observation, including weekends. Separate publication from first discovery. Identify the company's own exposure and any prior disclosure. A sector-wide figure alone cannot quantify a particular issuer's impact. Preserve later findings separately.
- **Measure incremental value.** Before observing outcomes, fix the trigger and horizon. Compare the original mean, the median and narrower peers at the same observations on new sessions. Track coverage, false alarms, subsequent level revisits and signed cash moves after costs against matched stocks. Count repeated observations within a session together and report missing outcomes. Evaluate hand-selected ideas separately to avoid mixing discretionary selection with scanner performance.

The desk's [prior tests](../docs/STATUS.md#shortlist-tests-on-new-dates) found more revisits to watched levels in both holdouts. The directional difference versus controls changed sign. Those results support a tool for prioritizing charts. Profitability of this new review workflow remains untested.
