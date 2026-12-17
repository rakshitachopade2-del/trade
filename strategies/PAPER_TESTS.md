# What happens after the desk shortlists a stock?

Open **Strategy research → Paper tests** on the Mac. **Forward paper test** follows signals saved before the modeled entry. **Retrospective replay** applies the same rules to recorded observations the desk could already look back on. Expand **Compare outcomes by news at the signal** to compare the groups. Refresh the page for the latest counts. [Open Paper tests](http://127.0.0.1:8000/desk#strategies/paper)

**New comparison on 16 December 2026.** See [Opening moves and strategy comparisons](OPENING_RESEARCH.md) for the independent time-of-day study, its fixed indicators and costs, and tests on identical level signals. The original benchmark and news protocol below remains separate.

## What counts as an opportunity

Protocol `live-cash-paper-v1` starts with the first eligible appearance of a stock in each of two displayed lists per trading session. Repeated five-minute appearances in that family count once. A stock can appear in both families. Signals require dated listed-option eligibility, a timely published chart scan, completed stock prices and checked corporate-action coverage. The initial market session is 30 November 2026. Earlier archive studies had different benchmarks, samples and news coverage.

| Paper rule | Direction at the price observation |
| --- | --- |
| Follow a large move | Long a stock outperforming Nifty by at least 1 percentage point over 30 minutes, short an underperformer. Use the displayed market outliers. |
| Fade a large move | Take the opposite direction on exactly the same stock and price window. |
| Fade with routine or unmatched news | Fade an outlier when its original news note was routine or had no timely match, with partial or complete source coverage. Otherwise stay flat and incur zero cost. |
| Level approach | On the displayed chart shortlist, go long near support or short near resistance. The existing technical ordering includes Bollinger Bands and RSI. |
| Opposite level direction | Reverse the direction of the level approach for a paired comparison. |

The baseline for staying flat is 0%. The news-conditioned and unconditional outlier rules share the same denominator of matured opportunities. The dashboard reports how many positions each rule took. A partial search can miss a material disclosure. The news classification and coverage are frozen at the original source cutoff, including when the desk publishes a corrected chart later. A news article found during a subsequent investigation cannot change an earlier paper decision.

## Modeled entry and exit

Allow at least one minute after the actionable scan publication. Use the first eligible five-minute bar opening at or after that time and the closing price 30 minutes later. Require six consecutive completed bars from the same stock, instrument token and trading session, with observed timestamps and reported volume on the entry and exit bars. Each price uses its first valid observed version. The ledger retains the entry and exit prices, receipt times for all six bars, and the data and rule identifiers. [Signal selection](../backend/app/paper_signals.py) · [Outcome calculation](../backend/app/paper_outcomes.py) · [Kite historical candle fields](https://kite.trade/docs/connect/v3/historical/)

Signed return is the percentage change in the underlying stock multiplied by the simulated direction. Each active position incurs an illustrative round-trip cost of 0.05% or 0.10% of stock notional. Actual spread, slippage, taxes and manual execution can differ. Outcomes are equal-weighted per matured opportunity within a method. Several observations can overlap or respond to the same market move. Gross direction and positive returns after costs answer different questions. Option profitability would require a preselected contract, expiry, size and timestamped executable prices.

A still-open window is pending. An elapsed window with incomplete observations is marked missing and retried. A window extending past the permitted continuous session close is ineligible. The local registration clock is read after the price/news decision commits. A forward signal must have been published after the protocol started and durably saved before entry. A restart can fill older gaps as retrospective records. The immutable key comprises the protocol version, date, stock and strategy family.

## First measured session

The protocol was registered at **12:56:42 IST on 30 November 2026**. At **12:59:42 IST**, 81 of 95 retrospective observations had complete outcomes. Fourteen were pending. Three additional observations had already been registered prospectively before their modeled 13:00 entries. Their outcomes were still pending.

| Retrospective method | Positions / opportunities | Positive after 0.05% cost / positions | Mean after 0.05% | Mean after 0.10% |
| --- | ---: | ---: | ---: | ---: |
| Follow the large move | 35 / 35 | 15 / 35 | −0.112% | −0.162% |
| Fade the large move | 35 / 35 | 17 / 35 | +0.012% | −0.038% |
| Fade with routine or unmatched news | 27 / 35 | 12 / 27 | −0.049% | −0.088% |
| Level approach | 46 / 46 | 18 / 46 | −0.002% | −0.052% |
| Opposite level direction | 46 / 46 | 19 / 46 | −0.098% | −0.148% |

Of the 35 outlier opportunities, 26 had no matching news with partial coverage, one had routine news with partial coverage and eight had unavailable checks. There were no specific-event cases in this outlier sample. The unconditional fade's small advantage disappeared at the higher cost. One partial session supplies little evidence about how any of these rules will perform across market conditions.

Bosch illustrates the importance of recording when a filing became known. When the outlier first appeared, the local news search had partial coverage and returned no match. The subsequent manual review found Friday’s split and bonus record-date filing. The paper test retained the original classification. The modeled entry and exit remain available in the private ledger. [Bosch’s filing](https://nsearchives.nseindia.com/corporate/BOSCHLTD2025_27112026124825_L2SErecorddateintimationupdated.pdf)

## Continued testing

**17 December.** The normal scanner is a private session viewer. [Paper tests](http://127.0.0.1:8000/desk#strategies/paper) reads the existing ledger at `private-data/strategies/paper-tests.sqlite3`. No new Kite observations are enrolled in the paper study. Read [the usage guidance](KITE_ACCESS.md) before further data collection. The [trend comparison](TREND_COMPARISON.md) describes a separate historical filing study and a synthetic software check.

Use the forward cohort to judge whether the results repeat on different days, whether they survive the higher cost, and whether the news group actually took enough positions to support a comparison. The separate January and March studies remain the benchmark for the level, hourly-confirmation and opening-range methods. [Earlier results](HISTORICAL_METHODS.md)
