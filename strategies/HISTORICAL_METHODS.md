# Which chart rules held up on fresh dates?

Research snapshot, 30 November 2026. **Use the level approach to prioritize charts. All three directional rules had negative average simulated stock returns after a hypothetical 0.05% round-trip cost in both periods.** The one-hour filter and the opening-range continuation rule remain research methods. The live desk retains its existing alerts.

We tested twelve preselected Indian stock-option underlyings over **14 trading sessions in January 2026 and 18 in March 2026**. Eleven stocks passed the January price check and all twelve passed in March. Both sets of picks and controls were saved before either was scored. The [frozen protocol](../docs/METHODS_TRIAL.md) describes the exact rules, exclusions and decision criteria.

## How often did the stock move in the predicted direction?

At each of nine fixed review times, a method could select up to five charts. After the bar reserved for manual review, we measured the next 30 minutes from the first open to the final close. A rise was favorable for a support reversal or upward continuation. A fall was favorable for a resistance reversal or downward continuation. Flat moves count in the denominator. The averages weight charts equally within a scan, scans equally within a day, and contributing days equally within a period.

| Method | Period | Scored charts | Positive / flat / negative | Favorable, day-weighted | Mean gross stock move | After 0.05% | After 0.10% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Existing level approach | January | 177 | 84 / 6 / 87 | 43.3% | −0.020% | −0.070% | −0.120% |
| Existing level approach | March | 177 | 89 / 2 / 86 | 50.9% | +0.007% | −0.043% | −0.093% |
| Level approach with one-hour confirmation | January | 65 | 32 / 0 / 33 | 49.1% | −0.029% | −0.079% | −0.129% |
| Level approach with one-hour confirmation | March | 77 | 38 / 0 / 39 | 48.2% | −0.012% | −0.062% | −0.112% |
| Opening-range continuation | January | 393 | 204 / 5 / 184 | 50.7% | +0.013% | −0.037% | −0.087% |
| Opening-range continuation | March | 531 | 260 / 4 / 267 | 49.5% | +0.003% | −0.047% | −0.097% |

The raw chart counts describe how many observations contributed. The day-weighted percentages give a busy session the same influence as a quiet one. Costs are sensitivity scenarios per observation on stock notional. The table gives neither a compounded portfolio return nor a realized fill. Charts can recur across times, and several stocks can respond to the same market move.

## Does the approach matter when distance is similar?

For each possible match, the control was another eligible stock in the same scan, on the same support or resistance side, moving away or flat. The two stocks could differ in distance from their levels by at most five hundredths of their respective prior-session range widths. Each control could be used once in a scan. A revisit required an observed high and low to bracket the stock's own watched level during the 30-minute window.

| Period | Matched charts / original picks | Matched scans / days | Approaching revisited | Control revisited | Difference |
| --- | ---: | ---: | ---: | ---: | ---: |
| January | 38 / 177 | 33 / 11 | 45.04% | 39.00% | +6.04 percentage points |
| March | 23 / 177 | 23 / 10 | 57.50% | 47.50% | +10.00 percentage points |

This met the predeclared threshold for **forward observation of the alert**. Only 61 of 354 picks had a suitable control. Omitting one contributing January session at a time gave a revisit difference ranging from −0.86 to +11.64 points. The March range was +3.70 to +16.67 points. The January estimate is sensitive to the day composition. Matching by side, time and proximity also leaves differences in each stock's volatility and industry.

On these same matched charts the subsequent reversal-direction stock move lagged the controls by **0.028 percentage points in January and 0.150 in March**. Touching the level and bouncing away from it are different outcomes. This matched subset is a comparison for understanding the alert, rather than a new live strategy.

## What did the other two methods add?

- **One-hour confirmation** kept support approaches when the last fully closed, session-aligned hourly candle rose and resistance approaches when it fell. It skipped 44 of 94 otherwise nonempty January scans and 56 of 117 in March. At times both lists had picks, its average signed move exceeded the unfiltered shortlist by just +0.007 and +0.003 percentage points, respectively. The filtered picks averaged a negative gross stock move in both months.
- **Opening-range continuation** followed a stock already outside the high or low of the first 15 minutes when the latest five-minute close moved farther in that direction. It measures persistence at scheduled check times. The same-time, direction-matched comparison with unselected stocks was +0.011 percentage points in January and −0.011 in March. Even January's gross move of 0.013% left little room for trading friction. This real-data rule is distinct from the fictional opening-range software demo and from the separate peer-relative overreaction screen.

Neither alternative met the predeclared conditions for a forward directional test. Prior December/February work on unusual peer-relative moves is recorded in the [strategy handoff](STRATEGY_STATUS.md). In the app, open **Strategy research → Overall** and expand the January/March comparison to inspect counts, outcomes and benchmarks.

## What fundamentals would require

The first fundamental input can come from public quarterly filings. The minimum useful record is the issuer and security identifier, fiscal period, consolidated or standalone basis, currency and units, original reported figures, document link, exchange dissemination time, local receipt time and any revision. Compare like-for-like figures against what was known in the earlier quarter. A restatement becomes usable at its own release time. Missing values remain unknown. An earnings-surprise measure would also need an estimate archived **before** the results. [NSE integrated financial filings](https://www.nseindia.in/companies-listing/corporate-integrated-filing)

For example, TCS published its consolidated results for the quarter ended 31 December 2025 on **12 January 2026**. A backtest on 5 January must still use an earlier filing. Start by tagging the latest known filing and its age, then test one sector-appropriate feature against the same chart screen. Banks and industrial companies require different definitions for some measures. Fundamentals and longer weekly/monthly filters contributed no signals to this trial. [TCS quarterly release](https://nsearchives.nseindia.com/corporate/TCS_CORPCS_12012026155540_PressReleaseletter.pdf)

The missing input for measuring **option** profitability is different. Define the contract-selection rule, call or put, expiry, entry and exit in advance. Then observe timestamped executable bid and ask quotes, size, delay and transaction costs. A correct forecast of a small stock move can still coincide with a loss on a long option as volatility and time value change. [Options Industry Council on option price behavior](https://www.optionseducation.org/referencelibrary/faq/option-price-behavior)
