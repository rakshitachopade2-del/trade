# How three stocks moved after quarterly results

Open **Quarterly results → Historical reactions to quarterly results** in the local desk. Choose a company and a fiscal quarter. The view pairs the original exchange filing and its reported profit with the first opening gap, subsequent stock and Nifty returns, and the number of closes it took for the stock to move one percentage point away from the index. The morning brief continues to show upcoming results separately.

## What the first session looked like

The pilot follows eight consecutive fiscal quarters per company, from March 2024 through December 2025. The 24 results were released between April 2024 and January 2026. The three companies and the one-percentage-point threshold were selected before calculating outcomes. Stock returns use the previous eligible close as the starting point and include the opening gap. Each row gives equal weight to each observed release for that company. [Study protocol](../docs/EARNINGS_REACTION.md)

| Company | First closes measured | Higher / lower | Median opening gap | Median first-close return | Median absolute first-close move | Median first-close excess over Nifty |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HDFC Bank | 7 of 8 | 5 / 2 | +0.91% | +1.07% | 1.25% | +0.08 pp |
| Infosys | 8 of 8 | 3 / 5 | −0.90% | −0.98% | 2.14% | −1.01 pp |
| TCS | 8 of 8 | 3 / 5 | +0.08% | −0.78% | 1.68% | −0.96 pp |

Of the 23 observed first closes, 18 were already at least one percentage point above or below the cumulative Nifty return. Four more crossed by the second close. One HDFC Bank path stopped at a special session before crossing. A separate HDFC Bank release took place during regular trading and needs intraday prices. The first closing threshold identifies a relative move. A rapid move between two observations can occur sooner or disappear before the close.

| Company | First crossed at close 1 | First crossed at close 2 | Timing unresolved | Complete 10-session paths |
| --- | ---: | ---: | ---: | ---: |
| HDFC Bank | 4 | 2 | 2 | 3 of 8 |
| Infosys | 7 | 1 | 0 | 6 of 8 |
| TCS | 7 | 1 | 0 | 2 of 8 |

## How the picture changed across sessions

Each cell gives the median cumulative stock return and its number of usable quarters. A path stops at a corporate-action ex-date or a special session under the pilot rules. As the sample changes across columns, the horizontal sequence need not describe any one quarter.

| Company | Session 1 | Session 2 | Session 5 | Session 10 |
| --- | ---: | ---: | ---: | ---: |
| HDFC Bank | +1.07% (7) | +1.32% (6) | +0.24% (5) | +1.58% (3) |
| Infosys | −0.98% (8) | −0.24% (8) | +1.35% (7) | +1.18% (6) |
| TCS | −0.78% (8) | −1.62% (8) | −0.25% (4) | +1.39% (2) |

## Reading a release

Infosys published its December 2025 quarter after the close on 14 January 2026. Its filing reported lower year-on-year profit attributable to owners. The exchange was closed the next day, so the study measures the first opening gap and first close on 16 January. The stock rose that session despite the reported profit decline. The local study shows its subsequent path alongside the benchmark. [Infosys financial statement, page 87](https://nsearchives.nseindia.in/corporate/Infosys_14012026160405_BM_Outcome_January142026.pdf#page=87) · [Exchange holiday circular](https://nsearchives.nseindia.com/content/circulars/CMTR72260.pdf) · [First-session NSE equity archive](https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_20260116_F_0000.csv.zip)

The archived timestamp is the earliest result-containing NSE attachment verified for that quarter. A result can circulate through other channels. Infosys's March 2024 results were already contained in a board filing under “Dividend.” For the December 2024 Infosys quarter an earlier archive entry has an inaccessible attachment. The accessible filing followed about 95 seconds later, also after the close. Both map to the same first session. [NSE announcements](https://www.nseindia.com/companies-listing/corporate-filings-announcements)

## Did higher reported profit coincide with a higher close?

Each quarterly filing supplies consolidated profit attributable to owners in ₹ crore and the reported figure for the same quarter a year earlier. The table counts the first close relative to the baseline for each comparable pair. All measured closes in these groups moved up or down.

| Company | Higher year-on-year profit · stock up / down | Lower year-on-year profit · stock up / down | Comparability exclusions |
| --- | ---: | ---: | --- |
| HDFC Bank | 1 / 1 | 1 / 0 | 5 quarters |
| Infosys | 1 / 5 | 2 / 0 | 0 |
| TCS | 2 / 4 | 1 / 1 | 0 |

Infosys closed lower after five of its six reported profit increases and higher after both reported declines. Those eight observations give little basis for either a “buy growth” rule or its opposite. Analyst estimates, guidance changes and other simultaneous news could matter. HDFC Bank's March and June 2024 filings identify the merger as a break in comparability. The investment-accounting transition also affected investment income or profit across the comparison periods. We conservatively excluded five of its profit comparisons and kept all quoted source figures and independently measurable price moves. [HDFC Bank March filing, page 10](https://nsearchives.nseindia.in/corporate/SEResultMarch2024_20042024143120.pdf#page=10) · [June filing, page 10](https://nsearchives.nseindia.in/corporate/SEResult30062024_20072024141517.pdf#page=10)

## How to use the history

The first open, first close and later drift answer different questions. The gap describes the move already present by the time the stock opened. The “Stock from first open” column measures what happened after that. A stock that finished above its pre-results close could still have declined after opening. A price history of eight releases gives context for when to inspect the chart and how large prior moves were. The limited sample, common exposure of two IT companies, other news and lack of a pre-release consensus series leave the next direction uncertain. Underlying movements alone cannot establish an options return or an earnings trading edge.

The workspace retains prices, verified filings, source evidence and each completed study locally. The filter and cost-free replay procedure are documented in the [protocol](../docs/EARNINGS_REACTION.md). The [storage map](../data/README.md#private-local-storage) identifies the exact files.
