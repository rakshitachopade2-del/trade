"""Code-only candidate selection from the desk's saved outputs (plan section 4, setups A, B and C).

A criterion the stored inputs cannot establish is listed in `unknown_checks`; it never counts as met.
A criterion that is known and fails excludes the stock with its reason.
"""

from ..loader import parse_timestamp

SETUP_A, SETUP_B, SETUP_C = "A_no_news_fade", "B_results_drift", "C_trend_pullback"
TIME_STOP_SESSIONS = {SETUP_A: 3, SETUP_B: 10, SETUP_C: 2}
A_MIN_ATR, A_MIN_EXCESS_PP = 2.0, 2.0
B_MIN_REACTION_ATR, B_LOOKBACK_SESSIONS = 1.5, 10
C_RSI_LONG, C_RSI_SHORT, C_MAX_NIFTY_AGAINST_PCT = 35.0, 65.0, 0.7
QUIET_NEWS, USABLE_COVERAGE = {"routine", "no_match"}, {"complete", "partial"}
NO_SECTOR = "This ideas rule does not evaluate sector peers. See Live moves for the separate sector comparison."


def value(item):
    return None if item is None else item.get("value")


def candidate(symbol, setup, direction, checks, unknown_checks, **extra):
    return {"symbol": symbol, "setup": setup, "rule_direction": direction, "checks": checks,
            "unknown_checks": unknown_checks, "time_stop_sessions": TIME_STOP_SESSIONS[setup], **extra}


def setup_a(row, daily, intraday):
    """Fade an extreme Nifty-relative move with no or routine news."""
    symbol = row["symbol"]
    move_atr = value(intraday.get("day_move_atr"))
    excess = row.get("excess_pp")
    if move_atr is None:
        return None, "Daily ATR or previous close unknown; the 2×ATR test cannot be made."
    if abs(move_atr) < A_MIN_ATR:
        return None, f"Day move {move_atr:+.2f} ATR is below {A_MIN_ATR} ATR."
    if excess is None or abs(excess) < A_MIN_EXCESS_PP:
        return None, f"Move against Nifty {excess} pp is below {A_MIN_EXCESS_PP} pp."
    news = (row.get("catalyst") or {}).get("news_context") or {}
    coverage = (row.get("catalyst") or {}).get("coverage_status")
    if news.get("kind") not in QUIET_NEWS or coverage not in USABLE_COVERAGE:
        return None, f"News check is {news.get('kind') or 'missing'} with {coverage or 'unknown'} coverage."
    direction = "short" if move_atr > 0 else "long"
    checks = {"day_move_atr": move_atr, "excess_pp_vs_nifty": excess, "news_kind": news["kind"],
              "news_coverage": coverage}
    return candidate(symbol, SETUP_A, direction, checks,
                     ["sector_peers: " + NO_SECTOR, "sector_wide: " + NO_SECTOR]), None


def setup_b(symbol, notices, daily_bars, atr, cutoff):
    """Drift after a results filing within the last 10 sessions with a first-session reaction ≥ 1.5 ATR."""
    sessions = sorted({b["date"] for b in daily_bars if b["date"] < cutoff.date()})[-B_LOOKBACK_SESSIONS:]
    filings = sorted((n for n in notices if n["symbol"] == symbol and n["status"] == "published"
                      and parse_timestamp(n["available_at"]) <= cutoff), key=lambda n: n["available_at"])
    if not filings:
        return None, "No published results filing is saved."
    filing = filings[-1]
    seen = parse_timestamp(filing["available_at"])
    by_date = {b["date"]: b for b in daily_bars}
    # The first full session opens after the filing was available (09:15 IST open).
    first = next((d for d in sorted(by_date) if seen < parse_timestamp(f"{d.isoformat()}T09:15:00+05:30")), None)
    if first is None or first not in sessions:
        return None, "The filing's first full session is not within the last 10 completed sessions."
    prior = max((d for d in by_date if d < first), default=None)
    if prior is None or not atr:
        return None, "Previous close or daily ATR unknown for the reaction session."
    reaction = (by_date[first]["close"] - by_date[prior]["close"]) / atr
    if abs(reaction) < B_MIN_REACTION_ATR:
        return None, f"First-session reaction {reaction:+.2f} ATR is below {B_MIN_REACTION_ATR} ATR."
    day = by_date[first]
    checks = {"filing_event_date": filing["event_date"], "first_session": first.isoformat(),
              "reaction_atr": reaction, "reaction_midpoint": (day["high"] + day["low"]) / 2,
              "reaction_high": day["high"], "reaction_low": day["low"], "filing_id": filing.get("key")}
    return candidate(symbol, SETUP_B, "long" if reaction > 0 else "short", checks,
                     ["surprise_direction: Year-on-year profit and revenue are not stored; the surprise is unknown, "
                      "not a proxy."]), None


def setup_c(row, daily, intraday, nifty_day_pct):
    """Pullback to a scanner level in the direction of the daily trend, with a turning RSI."""
    symbol, side = row["symbol"], row["direction"]
    trend = value(daily.get("trend"))
    want = "up" if side == "support" else "down"
    if trend is None:
        return None, "Daily trend unknown (needs 51 completed sessions)."
    if trend != want:
        return None, f"Daily trend is {trend}; a {side} pullback needs {want}."
    rsi, previous = value(intraday.get("rsi14_5m")), value(intraday.get("rsi14_5m_previous"))
    if rsi is None or previous is None:
        return None, "Five-minute RSI unknown."
    long = side == "support"
    if long and not (rsi <= C_RSI_LONG and rsi > previous):
        return None, f"RSI {rsi:.1f} is not ≤ {C_RSI_LONG} and turning up."
    if not long and not (rsi >= C_RSI_SHORT and rsi < previous):
        return None, f"RSI {rsi:.1f} is not ≥ {C_RSI_SHORT} and turning down."
    unknown_checks = []
    if nifty_day_pct is None:
        unknown_checks.append("nifty_against: Nifty's move since the previous close is not stored.")
    elif (-nifty_day_pct if long else nifty_day_pct) > C_MAX_NIFTY_AGAINST_PCT:
        return None, f"Nifty moved {nifty_day_pct:+.2f}% against the trade."
    checks = {"trend": trend, "level": row["level"], "level_side": side, "rsi14_5m": rsi, "rsi_previous": previous,
              "nifty_day_pct": nifty_day_pct}
    return candidate(symbol, SETUP_C, "long" if long else "short", checks, unknown_checks, level=row["level"]), None


def select(scan, *, daily, intraday, daily_bars, notices, cutoff, nifty_day_pct=None):
    """Return (candidates, excluded). daily/intraday/daily_bars are keyed by symbol."""
    relative = scan.get("relative_moves") or {}
    found, excluded = [], []

    def consider(result, symbol, setup):
        item, reason = result
        if item:
            found.append(item)
        else:
            excluded.append({"symbol": symbol, "setup": setup, "reason": reason})

    for row in relative.get("market_outliers") or []:
        s = row["symbol"]
        consider(setup_a(row, daily.get(s, {}), intraday.get(s, {})), s, SETUP_A)
    for s in sorted({n["symbol"] for n in notices if n["status"] == "published"} & set(scan.get("coverage") or {})):
        consider(setup_b(s, notices, daily_bars.get(s, []), value(daily.get(s, {}).get("atr14")), cutoff), s, SETUP_B)
    for row in scan.get("ranked") or []:
        s = row["symbol"]
        consider(setup_c(row, daily.get(s, {}), intraday.get(s, {}), nifty_day_pct), s, SETUP_C)
    found.sort(key=lambda c: (c["setup"], c["symbol"]))
    return found, excluded
