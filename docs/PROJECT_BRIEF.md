# Trade: private stock-options research assistant

Owner: Rakshit. Repository: https://github.com/rakshitachopade2-del/trade
Decision date: 31 October 2026. Display timezone: Asia/Kolkata.

## User's objective

Reduce the preparation and cognitive load of researching Indian stocks with listed options. Produce an evidence-backed shortlist and concise explanations before and during the session. The user makes the final decision and enters every order manually in the broker interface.

Research should combine price structure, Nifty/sector/peer relationships, company results and fundamentals, relevant news, contract execution conditions, and the user's eventual risk constraints. No win-rate target has been established; improvement must be measured, including costs and human reaction delay. A research screen is not a demonstrated trading edge.

## Settled constraints

- The tradable universe is stocks with listed options, with dated eligibility. Indices provide context initially; index strategies are a separate future experiment.
- Zerodha is the user's existing broker. Test the value and coverage of data access before buying it. No subscription or account connection is activated by this repo.
- Keep existing ChatGPT/Claude/Gemini subscriptions. No plan upgrade, paid inference, custom model training, or many-agent runtime is required for milestone 1.
- Earnings, financial comparisons and valuation matter as research inputs. A good company result does not guarantee a profitable call or supply a stop-loss floor. Missing consensus is not zero surprise.
- Compute deterministic features in code. LLMs can later extract and explain sourced evidence, with a separate adapter and measured quality.
- The app stores state independently of any chat. Work chat, local Codex and terminal sessions use repository documents for continuity.
- React + TypeScript, separate CSS modules, no Framer Motion. Python/FastAPI for numerical work. Start on a local computer; choose durable storage and hosting when real data requirements are demonstrated.
- Broker credentials, account data, trade exports and purchased data stay out of the public repository. This is a public code repository, not a public research-feed deployment.

## Stages

1. Engineering replay: fixed synthetic fixtures, strict validation, information-availability clock, transparent screening, evidence gaps. This proves software behavior only.
2. Real data trial: verify current stock-options universe, exact broker fields/coverage/authentication/permissions; validate a small licensed dataset. Add financial filings with source passages and first-seen timestamps. No evidence is invented to make a dashboard look complete.
3. Defined experiment: freeze a numerical setup, cost/fill/delay assumptions, exclusions, evaluation intervals and an experiment ledger. Underlying price outcomes remain distinct from options P&L.
4. Live collection and morning briefing: durable jobs, freshness, reconnect/backfill behavior and forward opportunity records. A running computer/server is required.
5. AI evidence integration: compare extraction accuracy, time saved, decision consistency, and prospective incremental value against the same numerical baseline.

## Requested research shortlists (29 November 2026)

Both lists cover stocks with listed options as of the research timestamp. Derive membership from dated contracts and effective changes, and show coverage and exclusions at each run. The number of stocks can change. [NSE contract information](https://www.nseindia.com/static/products-services/equity-derivatives-contract-information)

- **Quarterly results.** Run on request or schedule one explicit date and time in Asia/Kolkata. Scheduling defaults to off. Include today through the next weekday, inclusive. Friday covers Friday through Monday, Saturday covers Saturday through Monday, and Sunday covers Sunday and Monday. Holiday adjustments and annual-only events are deferred. Seed the calendar with previously announced meetings, then track revisions, cancellations and actual releases. Show the event date, time if disclosed, source notice and last successful update. An upcoming meeting establishes a date. Mark a result as published only when the filing is available. Preserve the original snapshot when a later notice arrives. Trial the exchange's Board Meetings, Announcements and financial filing feeds against its calendar. [NSE RSS](https://www.nseindia.com/static/rss-feed) · [NSE event calendar](https://www.nseindia.com/companies-listing/corporate-filings-event-calendar)
- **Intraday charts.** Give support and resistance highest priority, then Bollinger Bands, then RSI. Rank the underlying charts independently of earnings. Show the level's origin, distance, whether the gap is closing, and what would invalidate the setup. Allow manual watch levels and levels identified by the scanner. Notify once on a change such as first entering a watched zone. Show the timestamp and flag stale inputs.

### Proposed first trial

Start with a small permitted sample of 5–10 underlyings, dated eligibility, a few weeks of five-minute candles and a prior quarterly meeting notice with its outcome. On completed five-minute bars, test previous-session highs and lows as reproducible levels. Group by proximity relative to recent trading range and by whether price is approaching the level. Within comparable setups, use direction-specific Bollinger Band evidence first and RSI second. Show up to five candidates. These are trial settings. Keep each input and the rule version so the user can inspect a rank change.

Check earnings coverage and revisions against exchange notices, including a Friday-to-Monday replay. Log every shortlist before the outcome. Compare the new ranking with the same levels alone and the existing opening-range screen on later sessions. Measure minutes spent reviewing charts, useful charts in the top five, duplicate alerts and missed setups. An eventual options-return study needs the actual strike, expiry, timestamped bid/ask, costs and a realistic delay for manual execution.

Run collection, ranking and alerts locally. A signed-in Mac awake and online at the chosen time can prepare one brief while the user sleeps. Stop automatic collection by 15:30 IST each day. A morning job delayed beyond the cutoff skips that day's collection. Record permitted late runs at their actual time. The earnings job uses filing sources independently of the daily Kite login. Zerodha lists the live and historical data tier at ₹500 per app per month. Verify feed coverage and permitted use before a paid trial. [Kite pricing](https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/what-are-the-charges-for-kite-apis) · [Kite token lifetime](https://kite.trade/docs/connect/v3/user/)

For optional explanations, use the official **Sign in with ChatGPT** flow for eligible personal local apps. Keep research history locally and request only the plan allowance. The scanner can still publish its reasons when the allowance runs out. Use only inputs permitted for external processing and obtain consent for background AI use. [OpenAI integration guide](https://developers.openai.com/cookbook/articles/sign-in-with-chatgpt) · [Plan usage controls](https://help.openai.com/en/articles/20001542-using-your-chatgpt-plan-in-other-apps-and-sites) · [Kite data-use guidance](https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/can-i-use-historical-and-live-data-taken-from-kite-connect-api-on-other-platforms)

## Unknowns that do not block milestone 1

Available capital, affordable loss limits, daily attention window, actual options buying/selling style, holding period, past trade export, data licensing/retention rights, exact historical option coverage, and model integration eligibility. Leave account-specific values unset. Do not fabricate defaults that look like personal risk advice.

## Relationship to prior research

The research report `AI_Trading_Research_and_Build_Plan.pdf` was reviewed while creating this specification. Later user decisions narrow the first scope to options-listed stocks, Zerodha-first evaluation, subscription-conscious AI and a local VS Code workflow. This brief records those decisions; vendor prices and integration availability must be rechecked when used.
