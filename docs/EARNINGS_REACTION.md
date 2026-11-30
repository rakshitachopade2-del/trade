# Quarterly results and subsequent cash-price moves

## First study protocol

The unit of observation is one company's quarterly financial results released between 1 April 2024 and 31 March 2026. Before computing returns we selected HDFCBANK, INFY and TCS and the eight quarters ending March 2024 through December 2025. These companies provide both bank and IT observations. They form a convenience sample with substantial sector overlap. No minimum return or winning-quarter requirement determines inclusion.

Use the earliest verified public dissemination of the actual results identified in the NSE source search. Preserve the source document and distinguish its exchange timestamp from the time our app retrieved it. A board meeting notice alone cannot establish release time. Keep unavailable observations visible. Require dated listed stock-option evidence for inclusion in the scored study. The underlying NSE cash stock is the security being measured. The reference series is the Nifty 50 price index.

## Which session counts

1. Anchor the comparison at the close immediately before the first regular session that can react. A release before the open can affect that day's open. A release at or after the regular close, or on a non-trading date, can affect the next session. The first observable reaction across this interval is the opening gap. Overnight information can also affect it.
2. Keep results released from the open up to the close as unscored in this daily study. An intraday event needs an independently timed pre-release price. Flag uncertain or special sessions and gaps in the source series. Never bridge a missing required price.
3. For each of the first ten trading sessions compute the stock and Nifty cumulative percentage changes from their respective baseline closes. Subtract the two returns to get excess movement in percentage points. Show day 1, 2, 5 and 10 prominently. Measure drift from the first stock open separately.
4. For timing, count the first session whose **closing** cumulative excess movement reaches one percentage point in either direction. Fix that threshold before seeing results. Keep a full ten sessions without a hit distinct from an incomplete path. A day-one hit provides no minute-level timing. An opening gap and a closing threshold answer different questions.
5. Stop a path on a stock corporate-action ex-date or missing evidence that affects comparability. Earlier valid horizons can still contribute. Compute medians and counts over available observations at each horizon and report their denominators. Subtracting the Nifty return is a simple market comparison and does not control for sector exposure.

The retrospective outcome cutoff is 30 April 2026 at 23:59:59 India time. Each price must be complete and available by the cutoff. Archive publication assumptions and later retrievals must be identified as such. Reading a historical result now does not establish that this desk held it on its original release date.

## Interpretation

As a secondary descriptive check, group a company's available first-session observations by whether the same reported profit measure rose, fell or was flat versus the year-ago quarter shown in that filing. Keep the reporting scope, unit, current figure and prior-year figure together. Use one clearly identified measure within each company, exclude unavailable comparisons, and disclose changes in business scope where applicable. Counts of up and down closes within these groups may be small. This check does not use the size of the subsequent price move to select quarters.

These observations describe historical direction, magnitude and timing. They cannot isolate the cause of a move. A reported improvement in profit can accompany a price decline if expectations were higher. A surprise study would need a dated, pre-release expectation series. Estimating an options return would also need a specified contract, entry and exit quotes, spreads and costs. Keep this history independent from chart shortlist scores and scheduled-results notices.

## Reproduce the saved pilot

From the repository root on this Mac, run the following commands in order.

```sh
.venv/bin/python -m backend.app.earnings_release_sources
.venv/bin/python -m backend.app.earnings_price_sources --offline
.venv/bin/python -m backend.app.earnings_reaction_store
```

The first command reads the cached originals and verifies their hashes. On a new installation, missing originals are downloaded from public NSE sources. The market command above is explicitly offline. Omit `--offline` for an initial public-source capture. The last command imports normalized evidence and computes a study only when its identity is new. Source retrieval times are recorded separately from historical dissemination times. For date-only daily quotes and derivatives archives, the retrospective study models publication at 23:59:59 IST on the trade date.

The checked pilot catalog pins each reviewed filing and its timestamp. Local page transcriptions in `reviewed-fundamentals.json` are bound to the PDF and reviewed values by checksum. A clean installation without these transcriptions shows unknown figures. An explicit `--refresh` on the filing collector checks the source again and retains earlier bytes. Changed attachments or timing require review before use. This pilot covers a fixed catalog. A newly announced quarter appears in the morning briefing according to its usual rules and needs a verified catalog entry before joining a new historical study.

The saved study and its source tables live alongside the morning brief in `private-data/earnings/brief.sqlite3`. The read-only API serves the saved rows. [Study findings](../strategies/EARNINGS_REACTIONS.md) · [Storage map](../data/README.md#private-local-storage)
