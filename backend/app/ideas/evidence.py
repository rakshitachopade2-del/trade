"""Evidence pack for one candidate: pure functions over inputs already available at the data cutoff.

Every field is {"value", "source", "as_of"}. A value that the inputs cannot establish is None with a
"note" saying why. Nothing here reads a network or writes a store.
"""

import math
from datetime import date, datetime, timedelta
from itertools import pairwise
from statistics import mean, pstdev

from ..loader import IST, parse_timestamp

ATR_DAYS, EMA_FAST, EMA_SLOW, SWING_DAYS, VOLUME_DAYS = 14, 20, 50, 20, 20
LOCAL_DAILY = "Local aggregate of saved Kite five-minute cash candles"


def field(value, source, as_of, note=None):
    item = {"value": value, "source": source, "as_of": as_of.isoformat() if isinstance(as_of, datetime) else as_of}
    if value is None and note:
        item["note"] = note
    return item


def unknown(note, source=None, as_of=None):
    return field(None, source, as_of, note)


# Indicators. Inputs are oldest first.

def ema(values, span):
    if len(values) < span:
        return []
    k = 2 / (span + 1)
    out = [mean(values[:span])]
    for value in values[span:]:
        out.append(value * k + out[-1] * (1 - k))
    return out


def wilder_atr(bars, days=ATR_DAYS):
    """Wilder ATR over daily bars [{high, low, close}]; needs days + 1 bars."""
    if len(bars) < days + 1:
        return None
    ranges = [max(b["high"] - b["low"], abs(b["high"] - a["close"]), abs(b["low"] - a["close"]))
              for a, b in pairwise(bars)]
    value = mean(ranges[:days])
    for tr in ranges[days:]:
        value = (value * (days - 1) + tr) / days
    return value


def cutler_rsi(closes, period=14):
    """Equal-weighted gains and losses over the last `period` changes, as in chart_patterns.py."""
    if len(closes) < period + 1:
        return None
    changes = [b - a for a, b in pairwise(closes[-(period + 1):])]
    gain, loss = mean(max(c, 0) for c in changes), mean(max(-c, 0) for c in changes)
    return 100 * gain / (gain + loss) if gain + loss else 50.0


def bollinger(closes, period=20, width=2):
    if len(closes) < period:
        return None
    window = closes[-period:]
    mid, spread = mean(window), width * pstdev(window)
    return {"middle": mid, "lower": mid - spread, "upper": mid + spread}


# Daily (static) features: computed once per stock per session from bars before that session.

def daily_features(bars, day: date, source):
    """bars: [{date, open, high, low, close, volume, available_at}] for completed sessions, any order."""
    usable = sorted((b for b in bars if b["date"] < day), key=lambda b: b["date"])
    if not usable:
        note = "No completed daily bars before this session."
        return {k: unknown(note, source) for k in
                ("previous_close", "atr14", "ema20", "ema50", "trend", "previous_day", "previous_week", "swing20",
                 "avg_volume20", "sessions")}
    seen = max(b["available_at"] for b in usable)
    f = lambda value, note=None: field(value, source, seen, note)
    closes = [b["close"] for b in usable]
    fast, slow = ema(closes, EMA_FAST), ema(closes, EMA_SLOW)
    atr = wilder_atr(usable)
    trend = None
    if len(fast) >= 2 and len(slow) >= 2:
        last, rising_fast, rising_slow = closes[-1], fast[-1] > fast[-2], slow[-1] > slow[-2]
        if last > fast[-1] and last > slow[-1] and rising_fast and rising_slow:
            trend = "up"
        elif last < fast[-1] and last < slow[-1] and not rising_fast and not rising_slow:
            trend = "down"
        else:
            trend = "mixed"
    prior = usable[-1]
    week_start = day - timedelta(days=day.weekday())
    last_week = [b for b in usable if week_start - timedelta(days=7) <= b["date"] < week_start]
    swing = usable[-SWING_DAYS:]
    short = lambda n: f"Needs {n} completed sessions; {len(usable)} available."
    return {
        "sessions": f(len(usable)),
        "previous_close": f(prior["close"]),
        "atr14": f(atr, None if atr else short(ATR_DAYS + 1)),
        "ema20": f(fast[-1] if fast else None, None if fast else short(EMA_FAST)),
        "ema50": f(slow[-1] if slow else None, None if slow else short(EMA_SLOW)),
        "trend": f(trend, None if trend else short(EMA_SLOW + 1)),
        "previous_day": f({"date": prior["date"].isoformat(), "high": prior["high"], "low": prior["low"]}),
        "previous_week": f({"high": max(b["high"] for b in last_week), "low": min(b["low"] for b in last_week)}
                           if last_week else None, None if last_week else "No sessions in the previous week."),
        "swing20": f({"high": max(b["high"] for b in swing), "low": min(b["low"] for b in swing)}
                     if len(swing) == SWING_DAYS else None, None if len(swing) == SWING_DAYS else short(SWING_DAYS)),
        "avg_volume20": f(mean(b["volume"] for b in usable[-VOLUME_DAYS:]) if len(usable) >= VOLUME_DAYS else None,
                          None if len(usable) >= VOLUME_DAYS else short(VOLUME_DAYS)),
    }


def sessions_from_intraday(rows, complete_bars):
    """Aggregate saved five-minute rows [(bar_start, bar_end, o, h, l, c, v, available_at)] into daily bars.

    Only sessions with every expected bar are returned; a partial session is never a daily bar.
    """
    by_day = {}
    for row in sorted(rows):
        by_day.setdefault(parse_timestamp(row[0]).date(), []).append(row)
    out = []
    for day, items in by_day.items():
        if len(items) != complete_bars(day):
            continue
        out.append({"date": day, "open": items[0][2], "high": max(r[3] for r in items),
                    "low": min(r[4] for r in items), "close": items[-1][5], "volume": sum(r[6] for r in items),
                    "available_at": max(r[7] for r in items)})
    return out


# Intraday features at the data cutoff.

def intraday_features(bars, cutoff: datetime, daily, source, observed: datetime | None = None):
    """bars: today's five-minute bars [{bar_end, open, high, low, close, volume?, available_at}].

    A bar counts when it ended by the cutoff and was available by `observed` (the scan's as-of time).
    """
    observed = observed or cutoff
    rows = [b for b in bars if parse_timestamp(b["bar_end"]) <= cutoff and parse_timestamp(b["available_at"]) <= observed]
    rows.sort(key=lambda b: b["bar_end"])
    seen = max((b["available_at"] for b in rows), default=None)
    f = lambda value, note=None: field(value, source, seen, note)
    if not rows:
        return {k: unknown("No completed bars from this session by the cutoff.", source)
                for k in ("last_price", "opening_range", "rsi14_5m", "rsi14_5m_previous", "bollinger_5m",
                          "day_move_pct", "day_move_atr", "session_high", "session_low", "volume_vs_avg20")}
    closes = [b["close"] for b in rows]
    previous_close, atr = daily["previous_close"]["value"], daily["atr14"]["value"]
    move = closes[-1] - previous_close if previous_close else None
    volumes = [b.get("volume") for b in rows]
    avg_volume = daily["avg_volume20"]["value"]
    volume_ratio, volume_note = None, None
    if avg_volume and all(isinstance(v, int) for v in volumes):
        # shortcut: linear share of the session's 75 bars, until a same-time-of-day history is stored.
        volume_ratio = sum(volumes) / (avg_volume * len(rows) / 75)
        volume_note = "Proxy: cumulative volume against the 20-day average scaled by elapsed bars."
    out = {
        "last_price": f(closes[-1]),
        "opening_range": f({"high": max(b["high"] for b in rows[:3]), "low": min(b["low"] for b in rows[:3])}
                           if len(rows) >= 3 else None, None if len(rows) >= 3 else "The first 15 minutes are incomplete."),
        "rsi14_5m": f(cutler_rsi(closes), None if len(closes) > 14 else "Needs 15 bars."),
        "rsi14_5m_previous": f(cutler_rsi(closes[:-1]), None if len(closes) > 15 else "Needs 16 bars."),
        "bollinger_5m": f(bollinger(closes), None if len(closes) >= 20 else "Needs 20 bars."),
        "session_high": f(max(b["high"] for b in rows)),
        "session_low": f(min(b["low"] for b in rows)),
        "day_move_pct": f(100 * move / previous_close if move is not None else None, "Previous close unknown."),
        "day_move_atr": f(move / atr if move is not None and atr else None, "Daily ATR unknown."),
        "volume_vs_avg20": f(volume_ratio, volume_note if volume_ratio is None else None),
    }
    if volume_ratio is not None:
        out["volume_vs_avg20"]["method"] = volume_note
    return out


# Context: results, news, upcoming events, ban list and market.

def results_context(notices, symbol, cutoff):
    """Latest results filing known at the cutoff, from the quarterly brief's notices."""
    known = [n for n in notices if n["symbol"] == symbol and parse_timestamp(n["available_at"]) <= cutoff]
    published = sorted((n for n in known if n["status"] == "published"), key=lambda n: n["available_at"])
    if not published:
        return unknown("No published quarterly results notice is saved for this stock.", "NSE quarterly brief")
    last = published[-1]
    return field({"event_date": last["event_date"], "title": last["title"], "url": last["source_url"],
                  "period": last.get("period"), "id": last.get("key")}, last["source"], last["available_at"])


def upcoming_events(notices, exdates, symbol, cutoff, sessions_ahead):
    """Results meetings and ex-dates within the given future sessions (dates as ISO strings)."""
    window = set(sessions_ahead)
    meetings = sorted({n["event_date"] for n in notices if n["symbol"] == symbol and n["status"] != "published"
                       and n["event_date"] in window and parse_timestamp(n["available_at"]) <= cutoff})
    ex = sorted(d for d, symbols in exdates.items() if d in window and symbol in symbols)
    return field({"results_meetings": meetings, "ex_dates": ex, "sessions": list(sessions_ahead)},
                 "NSE quarterly brief notices and NSE corporate actions (saved by the scanner)", cutoff)


def ban_status(ban, symbol):
    """ban: {"symbols": set, "as_of", "source"} or None when the list could not be read."""
    if ban is None:
        return unknown("The NSE F&O ban list was not available.", "NSE F&O securities in ban period")
    return field(symbol in ban["symbols"], ban["source"], ban["as_of"])


def parse_ban_list(text):
    """NSE fo_secban.csv: a title line, then 'n,SYMBOL' rows."""
    symbols = set()
    for line in text.splitlines()[1:]:
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 2 and parts[1]:
            symbols.add(parts[1].upper())
    return symbols


def news_context(row):
    catalyst = (row or {}).get("catalyst")
    if not catalyst:
        return unknown("No news assessment was attached to this stock's scan row.", "Desk news check")
    note = catalyst.get("news_context") or {}
    return field({"kind": note.get("kind"), "label": note.get("label"), "coverage": catalyst.get("coverage_status"),
                  "status": catalyst.get("status"), "explanation": note.get("explanation"),
                  "item": note.get("source_item")}, catalyst.get("rule_version"), catalyst.get("move_end"))


def market_context(scan):
    market = (scan.get("relative_moves") or {}).get("market") or {}
    if market.get("status") != "observed":
        return unknown("Nifty 50 was not observed in this scan.", market.get("source"))
    return field({"name": market["name"], "window_return_pct": market["return_pct"],
                  "window_start": market["period_start"], "window_end": market["bar_end"]},
                 market["source"], market["available_at"])


def build_pack(candidate, *, cutoff, daily, intraday, results, news, events, ban, market, peers):
    """One JSON document per candidate. Derived evidence only; no raw candle dumps."""
    pack = {
        "symbol": candidate["symbol"], "setup": candidate["setup"], "rule_direction": candidate["rule_direction"],
        "time_stop_sessions": candidate["time_stop_sessions"],
        "data_cutoff": cutoff.astimezone(IST).isoformat(), "candidate_checks": candidate["checks"],
        "unknown_checks": candidate["unknown_checks"],
        "trend": {k: daily[k] for k in ("trend", "ema20", "ema50", "previous_close")},
        "levels": {"previous_day": daily["previous_day"], "previous_week": daily["previous_week"],
                   "swing20": daily["swing20"], "opening_range": intraday["opening_range"],
                   "scanner_level": candidate.get("level")},
        "indicators": {"rsi14_5m": intraday["rsi14_5m"], "rsi14_5m_previous": intraday["rsi14_5m_previous"],
                       "bollinger_5m": intraday["bollinger_5m"], "atr14_daily": daily["atr14"]},
        "today": {k: intraday[k] for k in ("last_price", "day_move_pct", "day_move_atr", "session_high",
                                            "session_low", "volume_vs_avg20")},
        "peers": peers,
        "results": results, "news": news, "upcoming": events, "fo_ban": ban, "market": market,
    }
    pack["inputs"] = sorted({(v["source"], v["as_of"]) for v in walk(pack) if v["source"]},
                            key=lambda pair: (pair[0], pair[1] or ""))
    return pack


def walk(node):
    if isinstance(node, dict):
        if {"value", "source", "as_of"} <= node.keys():
            yield node
        else:
            for value in node.values():
                yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)


def finite(*values):
    return all(isinstance(v, (int, float)) and math.isfinite(v) for v in values)
