"""As-of context from fully closed, regular NSE cash candles in the dated archive calendar."""

import json
from datetime import datetime, time, timedelta

from .cas_evidence import prior_cas_evidence
from .chart_trial import interval_bars
from .kite_capture_data import continuous_close
from .loader import IST, parse_timestamp
from .models import Bar

CONTEXT_VERSION = "completed-cash-timeframes-v1"
OPEN = time(9, 15)
CLOSE = time(15, 30)


def unknown(label, reason):
    return {"label": label, "status": "unknown", "bar_start": None, "bar_end": None,
            "available_at": None, "return_pct": None, "reason": reason}


def summarize(label, bars):
    if not bars:
        return unknown(label, "Required five-minute candles are missing or were unavailable at this scan.")
    opening, closing = bars[0].open, bars[-1].close
    return {"label": label, "status": "available", "bar_start": bars[0].bar_start.isoformat(),
            "bar_end": bars[-1].bar_end.isoformat(), "available_at": max(b.available_at for b in bars).isoformat(),
            "open": opening, "high": max(b.high for b in bars), "low": min(b.low for b in bars),
            "close": closing, "return_pct": 100 * (closing / opening - 1),
            "source": sorted({b.source for b in bars}), "rule_version": CONTEXT_VERSION, "reason": ""}


def intraday(index, symbol, sessions, cutoff, as_of, minutes, label, closes):
    width = timedelta(minutes=minutes)
    for day, kind in reversed(sessions):
        if day > as_of.date():
            continue
        if kind != "regular" or closes.get(day) is None:
            return unknown(label, "The reference session has special or unverified hours.")
        opening = datetime.combine(day, OPEN, IST)
        end = min(cutoff, datetime.combine(day, closes[day], IST))
        periods = (end - opening) // width
        if periods > 0:
            last = opening + periods * width
            return summarize(label, interval_bars(index, symbol, last - width, last, as_of))
    return unknown(label, "No full interval is covered by the archive before this scan.")


def calendar_candle(index, symbol, sessions, as_of, start, end, label, actions, checked_days, closes):
    # A cohort beginning in the middle of a calendar period cannot supply a whole bar.
    # Compare with the first possible weekday; a missing leading holiday is conservatively unknown.
    first_weekday = start
    while first_weekday.weekday() >= 5:
        first_weekday += timedelta(days=1)
    if not sessions or sessions[0][0] > first_weekday or sessions[-1][0] < end:
        return unknown(label, "The archive calendar does not cover the whole preceding period.")
    days = [(day, kind) for day, kind in sessions if start <= day < end]
    if not days or any(kind != "regular" or closes.get(day) is None for day, kind in days):
        return unknown(label, "This period includes an unsupported or unverified session.")
    if checked_days is not None and any(day not in checked_days for day, _ in days):
        return unknown(label, "A corporate-action check is missing for this period.")
    if any(s == symbol and start <= ex < end and known <= as_of.date() for s, ex, known, _ in actions):
        return unknown(label, "A known corporate-action ex-date falls inside this period.")
    bars = []
    for day, _ in days:
        rows = interval_bars(index, symbol, datetime.combine(day, OPEN, IST),
                             datetime.combine(day, closes[day], IST), as_of)
        if rows is None:
            return unknown(label, "At least one session lacks a complete, available price history.")
        bars.extend(rows)
    return summarize(label, bars)


def timeframe_context(index, symbol, sessions, as_of, actions=(), *, cutoff=None, checked_days=None, session_closes=None):
    """Session-aligned intervals; weekly/monthly use the immediately preceding finished calendar period."""
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("A timezone-aware scan time is required.")
    as_of = as_of.astimezone(IST)
    # Discard future session rows so later calendar evidence cannot alter a blind scan.
    sessions = sorted((day, kind) for day, kind in sessions if day <= as_of.date())
    closes = {day: CLOSE for day, _ in sessions} if session_closes is None else session_closes
    cutoff = min(cutoff, as_of) if cutoff is not None else as_of
    rows = [intraday(index, symbol, sessions, cutoff, as_of, n, label, closes)
            for n, label in ((15, "15m"), (30, "30m"), (60, "1h"), (240, "4h"))]
    monday = as_of.date() - timedelta(days=as_of.weekday())
    month = as_of.date().replace(day=1)
    rows.append(calendar_candle(index, symbol, sessions, as_of, monday - timedelta(days=7), monday, "1w", actions, checked_days, closes))
    rows.append(calendar_candle(index, symbol, sessions, as_of,
                                (month - timedelta(days=1)).replace(day=1), month, "1mo", actions, checked_days, closes))
    if session_closes is not None:
        for row in rows:
            if row["status"] == "available":
                row["rule_version"] = "completed-continuous-cash-timeframes-v2"
    return rows


def session_chain(db, today, stamp, previous_evidence):
    """Follow only verified preceding sessions. An absent or conflicting link stops the chain."""
    if previous_evidence and previous_evidence.get("completed_bars") == 75:
        previous = datetime.fromisoformat(previous_evidence["session_date"]).date()
        if previous >= today:
            raise ValueError("Invalid previous-session reference")
        db.execute("INSERT OR IGNORE INTO context_session_links VALUES (?,?,?)",
                   (today.isoformat(), previous.isoformat(), previous_evidence["available_at"]))
    earliest = (today.replace(day=1) - timedelta(days=1)).replace(day=1) - timedelta(days=7)
    links = {}
    for day, prior in db.execute("""SELECT session_date,prior FROM context_session_links
            WHERE session_date>=? AND observed_at<=?""", (earliest.isoformat(), stamp)):
        links.setdefault(day, set()).add(prior)
    day = today
    sessions = [(day, "regular")]
    while day > earliest:
        priors = links.get(day.isoformat(), set())
        if len(priors) != 1:
            break
        prior = datetime.fromisoformat(next(iter(priors))).date()
        if prior >= day:
            break
        sessions.append((prior, "regular"))
        day = prior
    return sorted(sessions)


def live_chart_context(db, symbols, batches, previous_evidence, cutoff, observed):
    """Aggregate only candle versions and session evidence known at scan publication."""
    stamp = observed.isoformat(timespec="microseconds")
    sessions = session_chain(db, cutoff.date(), stamp, previous_evidence)
    if not symbols:
        return {}
    first_day = sessions[0][0]
    floor = datetime.combine(first_day, OPEN, IST).isoformat()
    checks = db.execute("""SELECT session_date,symbols FROM context_exdates WHERE session_date>=?
                           AND observed_at<=? ORDER BY session_date,observed_at""", (first_day.isoformat(), stamp))
    checked = {datetime.fromisoformat(day).date(): json.loads(names) for day, names in checks}
    actions = [(name, day, day, "NSE ex-date check") for day, names in checked.items() for name in names]
    # Today's live batches come from the dated option universe. Earlier days
    # need their own eligibility evidence before assigning shorter stock hours.
    memberships = {}
    for day, kind in sessions:
        if kind == "regular" and continuous_close(day, cas_eligible=None) is None and day != cutoff.date():
            memberships[day] = prior_cas_evidence(day, observed)
    result = {}
    for symbol in symbols:
        if symbol not in batches:
            continue
        token, _ = batches[symbol]
        prices = db.execute("""SELECT bar_start,bar_end,available_at,open,high,low,close,volume,source
            FROM scan_candle_versions WHERE symbol=? AND token=? AND bar_start>=? AND bar_start<?
            AND available_at<=? ORDER BY bar_start,available_at""",
                            (symbol, token, floor, cutoff.isoformat(), stamp))
        index = {}
        for start, end, seen, opening, high, low, closing, volume, source in prices:
            bar = Bar(symbol, parse_timestamp(start), parse_timestamp(end), parse_timestamp(seen),
                      opening, high, low, closing, volume, source)
            index[symbol, bar.bar_start] = bar
        closes = {}
        for day, kind in sessions:
            eligible = True if day == cutoff.date() else None
            evidence = memberships.get(day)
            if evidence is not None:
                if symbol in evidence["members"]:
                    eligible = True
                elif symbol in evidence["ineligible_members"]:
                    eligible = False
            closes[day] = continuous_close(day, cas_eligible=eligible, regular=kind == "regular")
        frames = timeframe_context(index, symbol, sessions, observed, actions, cutoff=cutoff,
                                   checked_days=checked.keys(), session_closes=closes)
        for frame in frames:
            if frame["status"] != "available":
                continue
            start, end = parse_timestamp(frame["bar_start"]).date(), parse_timestamp(frame["bar_end"]).date()
            basis = [v for d, v in memberships.items() if v is not None and start <= d <= end]
            if basis:
                frame["session_sources"] = [
                    {k: v[k] for k in ("source_url", "source_sha256", "observed_at")} for v in basis]
                frame["available_at"] = max(parse_timestamp(frame["available_at"]),
                                            *(parse_timestamp(v["observed_at"]) for v in basis)).isoformat()
        result[symbol] = frames
    return result
