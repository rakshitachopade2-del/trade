# What the Trade Research Desk does

**Continuing the research?** Start with the [review procedure](RESEARCH_RUNBOOK.md) and the last dated [research checkpoint](RESEARCH_LOG.md). These explain how to reconstruct a decision, compare it with the alternatives and leave the next reviewer a verifiable record.

**Try [Blind review](http://127.0.0.1:8000/desk#strategies/blind)** for a four-round test of which list helps you find charts worth a second look. It uses only fictional stocks. See the [procedure and limits](RESEARCH_LOG.md#2026-12-17-1029-ist--blind-chart-review-v1).

**17 December 2026 · [Prior trend and earnings gaps](TREND_COMPARISON.md).** The historical comparison has 19 usable filings out of 24. Five rules were also checked on invented price paths. Neither study warrants a trade recommendation. The [daily scanner](KITE_ACCESS.md) now shows session prices and news without recording new prices or running paper trades. References below to archived reviews, alerts, paper scoring and Trade ideas describe saved-data features. They are paused for current session prices.

Project snapshot dated **30 November 2026**, with stock review and scheduling updates on **14 December**. All market times in this folder are India Standard Time (IST).

The Trade Research Desk is a private app for someone who manually trades options on individual Indian stocks. Before the session, it answers *which companies have quarterly results coming up?* During the session, it answers *which stock charts deserve my attention right now, and why?* The trader reads the evidence, decides whether there is a trade, and enters any order personally in the broker terminal.

The unit the desk ranks is **one chart of the underlying cash stock**. If a company has listed stock options at the time of a scan, its NSE equity chart can enter the screen. The roster changes over time. A place on the shortlist says nothing by itself about a particular option's strike, expiry, bid–ask spread or likely return. For a new AI conversation, attach this overview and the [strategy status and research prompt](STRATEGY_STATUS.md). Both files can be read without running the app.

## What a day with the desk looks like

**16 December update** — [Opening moves and paper comparisons](OPENING_RESEARCH.md) explains the early snapshots, first 15 minutes, rolling comparison and nine paper strategies. It includes historical results and a matched test of whether the indicators improve the same support and resistance shortlist.

The Quarterly results tab also includes **Historical reactions to quarterly results**. Explore eight reported quarters each for HDFC Bank, Infosys and TCS, with filed profit, price and benchmark changes, and timing. The [earnings study](EARNINGS_REACTIONS.md) includes the findings and a worked example.

| When and where | What the trader sees | How it helps |
| --- | --- | --- |
| **On demand · Stock review** | [Look up a stock by company name or symbol](STOCK_REVIEW.md), even outside the shortlist. Compare two windows, inspect the sector peers and identify missing evidence. | Challenge a reversal idea by also checking what would support continuation. |
| **On demand or scheduled once · Quarterly results** | Upcoming quarterly-results meetings and confirmed published filings, with source links, dates and the last successful check. Friday's brief covers Friday through Monday, including weekend announcements. | Check for an upcoming event before deciding whether to hold a position overnight or through the weekend. A meeting date establishes when to pay attention. The earnings outcome is unknown until the filing arrives. |
| **After the market opens · Chart shortlist** | With the Kite collector signed in, the desk checks completed five-minute stock candles. The first regular candle ends at 09:20. The ranking needs 20 completed candles, making 10:55 the earliest eligible cutoff. A scan can return anywhere from zero to five charts. | Start with charts approaching the previous regular session's high or low. Open a candidate to see the actual level, distance, direction, Bollinger Band and RSI readings, and the time the data was observed. |
| **During the session · Watch levels & alerts** | Save a price of interest manually, or review a scanner-generated alert when a qualifying chart enters a watched zone. Alerts appear in the desk and remain in the local history. | Follow a prior observation without continually reopening the chart. An alert asks for a fresh look. A repeated appearance on the shortlist can belong to the same move. |
| **During or after the session · Strategy research** | **Overall** shows what happened in the historical tests. **Support & resistance** and **Relative moves** show the rules, reasons, qualifying charts and coverage. The relative view also flags unusual moves that fall outside the stricter reversal setup. | Compare explanations for the same market moment. Inspect the completed candles, form a view, then reveal the subsequent price movement. An empty shortlist is a valid outcome. |

The quarterly brief uses NSE filings and dated options membership, independently of the daily Kite login. It follows the date window through the next weekday. Exchange holidays beyond weekends are a future refinement of that window. Run the brief manually or schedule a single future check on the Mac, for example at 06:00 IST. Live collection stops by 15:30 IST. Later filings can appear in the next morning's brief if its sources carry them. On-time collection requires the Mac to be logged in, awake and online. A late collection carries its actual timestamp.

For a concrete example, imagine opening the results brief on Friday and seeing a Saturday board meeting. That is a reason to read the issuer's notice before carrying exposure into the weekend. On the same Friday, the chart desk may show a different stock approaching yesterday's low. Its rank comes from the price rule. The meeting and the price setup answer different questions, and either list can be empty.

## How the app produces an answer

1. **Establish eligibility and coverage.** Dated stock-option records determine which individual companies can be considered. Nifty provides market context. A missing price or an unverified prior session can prevent a chart from being ranked. The UI shows coverage and freshness so the trader can distinguish an empty scan from an incomplete one.
2. **Apply repeatable rules to completed prices.** Support and resistance take priority. For comparable approaches, the screener uses Bollinger Bands and then RSI to order charts. A second method asks whether the stock has also moved unusually far relative to other eligible stocks. Completed 15-minute, 30-minute, one-hour, four-hour, weekly and monthly candles add context where history supports them. The [strategy status](STRATEGY_STATUS.md) gives the thresholds, benchmarks and test results.
3. **Preserve what was known.** Local records keep sources, timestamps, rankings and rule versions. A historical review freezes the shortlist before looking at later prices. Live captures store actual receipt times. For the retrospective minute archive, the tests model when a completed candle became available. That assumption affects how closely replay can represent a live decision.
4. **Keep the desk usable between chats.** The React interface calls a Python/FastAPI service on the user's Mac. SQLite and private local files retain filings, candles, watches, scans and study results across days. Replaying a saved study uses zero Kite requests and zero model calls. The optional **Explain the ranking with ChatGPT** button uses the local Codex sign-in and a fixed educational prompt. The stock lists are computed in code and a new chat can pick up the research from these documents.

## What the trader gains, and what remains to be measured

The clearest result so far is about **where to look**. Across two historical periods with 12 preselected stocks, there were 229 scan times with a complete matched comparison and a nonempty level shortlist. At those times the desk surfaced 466 chart appearances, about **two per scan**, from 2,583 eligible chart appearances. These are repeated observations of stocks across time. The study did not time a human reviewing them.

Shortlisted stocks revisited their watched level more often than the other eligible stocks in both periods. The subsequent move in the anticipated reversal direction favored the shortlist in December and the other stocks in February. A stock can reach yesterday's low and keep falling. The demonstrated use is prioritizing attention around a price level. A consistently profitable reversal or option trade remains an open question. [Study design](../docs/SHORTLIST_TEST.md) · [Replication](../docs/SHORTLIST_REPLICATION.md)

| Workstream | Status at this snapshot |
| --- | --- |
| Morning filings | The daily alarm was removed on 14 December. Manual and one-time checks are available. The saved 30 November–1 December window showed partial coverage of 218 eligible issuers and zero confirmed events. Two weekday archives were missing. An on-clock 06:00 run still needed observation at this snapshot. |
| Market-hours desk | On 30 November, Kite supplied opening prices across all 218 listed-option stocks. At 09:40, 217 had complete references and were warming up for ranking. TECHM was excluded on its ex-date. Full-day alert volume and review outcomes remain to be measured. [Live session record](../docs/STATUS.md#market-open-check-on-30-november) |
| Historical research | October and November 2025 supplied exploratory replays. December 2025 and February 2026 tested shortlist usefulness over 33 sessions. A second study on 32 sessions in January and March 2026 compared similar-distance stocks, hourly confirmation and continuation beyond the opening range. All six windows have been examined. [Directional results and cost scenarios](HISTORICAL_METHODS.md) |
| Broader context | The live desk checks NSE filings and two business news feeds for each displayed observation. A 30-minute move of at least 2 percentage points relative to Nifty with only routine news can enter manual review. Source gaps are displayed. Live moves includes dated broad-sector comparisons. Narrower peer matching and point-in-time fundamental scoring remain open. |
| Trading outcomes | Human review time, useful alerts per session and missed opportunities still need prospective measurement. Estimating option returns would also need an explicit contract choice, timestamped tradable quotes, execution delay and costs. |

The earlier local paper trial recorded observed shortlists before modeled entry and tracked 30-minute cash-stock outcomes, with matched directions, original news categories and two cost scenarios. [Paper trial and first results](PAPER_TESTS.md)

## Using this folder

**On the owner's Mac**, open `Open Research Desk.command` from the repository. Open **Live moves & news** for price-ranked stocks and the possible news behind each move. **Quarterly results** opens the morning brief. **Strategy research → Overall** shows the historical tests. The desk lives at `/desk`. The historical views work from saved inputs. The separate demo at `/` uses prominently labelled fictional data to demonstrate software behavior. **Chart shortlist** needs the market-hours collector and a Kite sign-in on the Mac.

**For a friend or a new AI chat**, share this overview, the strategy status and the [January/March results](HISTORICAL_METHODS.md). The strategy status ends with a prompt for investigating what other researchers use, the evidence behind it and how one proposed change could be tested against today's baseline. The files contain aggregate findings and rule definitions. The private databases, raw candles and broker credentials stay on the owner's machine.

**When the strategy changes**, update the snapshot date and the strategy status together. Record the rule version, evidence period, comparison group, measured outcome and remaining uncertainty. Keep older results linked to the rule that produced them. The repository's [project brief](../docs/PROJECT_BRIEF.md), [historical chart trial](../docs/CHART_TRIAL.md) and [dated project log](../docs/STATUS.md) provide the implementation history.
