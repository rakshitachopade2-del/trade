# Kite Connect for this private research desk

**Terms rechecked 17 December 2026 · Personal use in India**

## Decision before expanding collection

The [Kite terms](https://kite.trade/terms/) allow a private personal interface in general. Section 2(a) restricts public display and prohibits API or live-data use for virtual or mock trading apps. Section 4(b) restricts building databases and keeping permanent copies of API content without express permission or an applicable legal exception. Section 5 separately requires compliance logs for at least five years or as applicable. That logging requirement does not by itself settle price retention. The [instrument master instructions](https://kite.trade/docs/connect/v3/market-quotes/) describe a daily download and local storage of the instrument list. Do not extrapolate that instruction to storing candle or quote histories.

Earlier versions of the desk saved candles and scored hypothetical stock entries and exits. I could not verify a private exception covering those uses. [A similar personal analytics question](https://kite.trade/forum/discussion/16353/using-zeroda-data-while-complying-with-data-usage-terms-and-conditions-fully) was referred to support. A written answer should cover each use separately. There is also [Zerodha guidance on other platforms](https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/can-i-use-historical-and-live-data-taken-from-kite-connect-api-on-other-platforms).

**Current workflow pending clarification.** The daily scanner uses an in-memory display for personal chart checks. It does not start a paper worker, save the Kite roster or save new candle or quote observations. The news and sector feeds keep their separate caches. Earlier ledger entries remain intact. Keep the older archive and paper command-line tools off broker data while permission is unresolved. Press **Control+C** in the scanner terminal to stop the watch and wait for the stop message and shell prompt. The local dashboard can stay open. Avoid sending broker data to AI services or selecting AI analysis in Trade ideas. Keep existing records private and ask how to handle retention. Use synthetic tests or an independently licensed research dataset for further experiments. No new paid data or model service is needed for software checks.

## Draft for [Zerodha Support](https://support.zerodha.com/)

**Subject — Private Kite Connect research, data retention and hypothetical return calculations**

Hello Zerodha team,

I use one paid Kite Connect app privately in India. I am the only user and place orders manually in the broker terminal. I paused new price storage and hypothetical scoring after testing these locally. I would like written guidance on sections 2(a), 4(b) and 5 before continuing or expanding this work.

1. May I compute intraday stock and sector comparisons on my computer using current quotes or WebSocket data? Which inputs may I cache, for how long and in what form?
2. May I keep a local database of instrument lists, historical five-minute candles, live-derived candles and option bid/ask snapshots for personal research? Please distinguish these data types and advise how to handle existing local records, including on expiry of my subscription.
3. May I calculate returns after historical stock signals? Separately, may I record a signal and later measure a hypothetical entry and exit on subsequent live prices without placing an order? Does either use fall within the restriction on virtual or mock trading apps?
4. May I retain derived indicators, signal timestamps or aggregated statistics? What must I retain for compliance logs? May I send any derived statistics or price fields to an external AI service for private analysis?
5. If any of these uses need an additional licence or approval, which permissions should I obtain, and are there any daily market-data limits in addition to the published per-second rates?

Thank you.

## Capacity and budget

[Zerodha lists Connect at ₹500 per app per month](https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/what-are-the-charges-for-kite-apis), including live and historical data. The creation screen showed 500 credits for 30 days. Requests do not individually consume those credits. Check [the developer console](https://developers.kite.trade/) for the actual expiry and renewal balance. Neither was checked for this review.

| Resource | Published capacity | Desk implication |
|---|---|---|
| [Historical candles](https://kite.trade/docs/connect/v3/exceptions/) | 3 requests per second | Use one shared limiter. The existing collector spaces starts by 0.37 seconds within its process. |
| [Five-minute history](https://kite.trade/forum/discussion/16416/historical-data) | Forum guidance of 100 days per request for one instrument | Check the date range before requesting. A range limit is different from a daily quota. |
| [Full quotes](https://kite.trade/docs/connect/v3/market-quotes/) | Up to 500 instruments per batch, [1 request per second](https://kite.trade/docs/connect/v3/exceptions/) | One batch can cover the 218-stock example plus a small contract sample. |
| [Streaming](https://kite.trade/docs/connect/v3/websocket/) | Up to 3,000 instruments per connection and 3 connections per key | A single connection would cover the proposed watchlist. |
| [Other endpoints](https://kite.trade/docs/connect/v3/exceptions/) | Default 10 requests per second | Respect endpoint-specific limits, stop on authorization failures and back off on 429. |

The rate table does not promise unlimited daily market-data volume. Keep one feed for all research methods, separate calls by endpoint, count attempts and retries without logging secrets, and show stale data after gaps. The current collector requests history for each stock each round. In an ideal complete 218-stock watch from 09:20 through 15:25, 74 rounds × 218, plus 218 prior histories, one session check and 68 index updates equals **16,419 historical requests**. This is a code-based estimate excluding retries, ex-dates, missed rounds and other endpoints. At 0.37 seconds between starts, launching a typical 218-stock round takes about 80 seconds before final network delays. If approved, prefer a single shared live stream with verified timestamps, reconnection checks and targeted gap repair. No feed changes were made in this review.

### When to examine options

First establish that the underlying selection survives unseen sessions. For a later execution study, predefine an expiry and the nearest strike plus one on either side. Five stocks × three strikes × calls and puts × one expiry gives at most 30 contracts, or 249 instruments with 218 stocks and one index. Verify dated instrument identity, lot size, actual bid/ask prices and available size at entry and exit, receipt times, spread, delay, slippage, fees and expiry risk. Missing or stale quotes mean an unknown result. A last price or candle cannot establish an executable fill.

[Kite history](https://kite.trade/docs/connect/v3/historical/) documents continuous daily futures history. [Kite's forum guidance](https://kite.trade/forum/discussion/14682/how-can-i-download-historical-option-chain-data) says expired options history is unavailable. Do not infer historical option-chain prices or option returns from these stock tests. Use a licensed historical quote source or an expressly approved prospective study if that stage is reached.
