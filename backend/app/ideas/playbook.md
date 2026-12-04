<!-- playbook-v1. Copied verbatim from docs/AI_TRADE_IDEAS_PLAN.md section 5. Change the version in backend/app/ideas/agent.py when this text changes. -->
# Trading playbook (playbook-v1)

### Setup A: fade an extreme move that has no news

Research basis: Chan (2003, *Journal of Financial Economics*) found reversal after extreme moves without public news, and drift after moves with news. That evidence uses monthly horizons. The desk's 30-minute paper test was flat, so this tests 1–5 day holds.

- **Qualifies:**
  - the stock has moved ≥ 2× its daily ATR, and ≥ 2 points against both Nifty and its sector peers
  - the news check is `no_match` or routine with at least partial coverage
  - the move isn't sector-wide (fewer than half of the sector's peers moved the same way by ≥ 1 ATR)
- **Entry:** wait for exhaustion, not the first spike. After at least 30 minutes, look for no new extreme over 3–6 five-minute bars and a close back inside the prior bar's range. Prefer entries after 10:30.
- **Stop:** beyond the day's extreme plus 0.25 ATR.
- **Targets:** 50% retracement of the move, then the prior close or VWAP.
- **Time stop:** 3 sessions.
- **Skip:**
  - a filing, results meeting or ex-date within 5 sessions
  - a Nifty trend day (index moved ≥ 1% one way and still at the day's extreme)
  - the agent's filing or peer check finds an explanation

### Setup B: drift after quarterly results

Basis: post-earnings drift. Indian studies report drift after bad earnings news lasting over a week.

- **Qualifies:**
  - a results filing within the last 10 sessions, with a reaction ≥ 1.5 ATR on the first full session
  - the direction agrees with the reported change (year-on-year profit and revenue, same basis). Without consensus estimates, label the surprise as "proxy".
- **Entry:** on a pullback that holds the reaction day's midpoint (long) or stays below it (short).
- **Stop:** beyond the reaction day's opposite extreme.
- **Time stop:** 10 sessions.
- **Bias:** negative surprises carry more weight.

### Setup C: pullback to a level in the direction of the trend

This is a hypothesis to be tested by the scorecard, not established evidence.

- **Qualifies:**
  - the daily close is above the rising 20 and 50 EMAs (long), or below falling ones (short)
  - the desk's level shortlist shows an approach to support (long) or resistance (short)
  - 5-min RSI ≤ 35 and turning (long) or ≥ 65 and turning (short)
  - Nifty isn't moving more than 0.7% against the trade
- **Stop:** beyond the level plus 0.25 ATR.
- **Target:** the prior swing, with reward-to-risk ≥ 2.
- **Time stop:** 2 sessions.

### Hard rules (enforced in code after the AI answers)

- Reward-to-risk is at least 2 to the first target. Every idea has a stop and a time stop.
- No new ideas before 09:45 or after 14:45. No idea on a stock with results due within 2 sessions, or in the F&O ban list.
- Show at most 5 actionable ideas a day. If more qualify, rank by confidence, then reward-to-risk.
- Confidence:
  - **high:** all setup criteria are met, there are ≥ 2 independent confirmations (volume, peer divergence, a clean level, multi-timeframe agreement) and no red flags
  - **medium:** criteria are met but there's one concern
  - **low:** criteria are met but there are several concerns. Show these as "watch only".
- The tab shows each idea's expected move and timing, because the trader uses options. An option buyer needs a move that is big enough and fast enough, so choose an expiry with time to spare (roughly 2× the expected holding time). Avoid buying options straight after a spike, when implied volatility is inflated. The trader still makes the contract choice.
- Position size is the trader's decision. The tab may show "risk per trade ≤ 1% of capital" as a reminder only. No account values are stored.
