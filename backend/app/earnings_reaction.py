"""Descriptive cash-equity reactions to timestamped quarterly releases."""

from bisect import bisect_left
from collections import Counter, defaultdict
from collections.abc import Mapping
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from statistics import median

from .loader import IST, parse_timestamp

RULE_VERSION = "quarterly-cash-reaction-v1"
DAYS = 10
HORIZONS = (1, 2, 5, 10)
OPEN, CLOSE = time(9, 15), time(15, 30)
THRESHOLD_PP = Decimal("1")


def _stamp(value):
    return parse_timestamp(value.isoformat() if isinstance(value, datetime) else value)


def _date(value):
    return date.fromisoformat(value) if isinstance(value, str) else value


def _calendar(rows):
    sessions = {}
    for row in rows:
        day = _date(row["date"] if isinstance(row, Mapping) else row)
        kind = row.get("kind", "regular") if isinstance(row, Mapping) else "regular"
        if day.weekday() >= 5 and kind == "regular":
            kind = "special"
        if day in sessions and sessions[day] != kind:
            raise ValueError(f"Conflicting session types on {day}.")
        sessions[day] = kind
    return sorted(sessions), sessions


def _price(row, field, day, as_of):
    # Date-only archive rows have estimated end-of-day availability. More precise
    # field timestamps still cannot make the open/close observable before it occurs.
    available = (row or {}).get(f"{field}_available_at") or (row or {}).get("available_at")
    earliest = datetime.combine(day, OPEN if field == "open" else CLOSE, IST)
    usable = _stamp(available) if available else datetime.combine(day, time(23, 59, 59), IST)
    if as_of < max(earliest, usable):
        return None, "price_unavailable_as_of"
    if row is None:
        return None, "missing_price"
    try:
        value = Decimal(str(row[field]))
        if value.is_finite() and value > 0:
            return value, None
    except (InvalidOperation, KeyError, ValueError):
        pass
    return None, "missing_price"


def _pair(prices, symbol, benchmark, day, field, as_of):
    values = []
    for label, name in (("stock", symbol), ("benchmark", benchmark)):
        row = prices.get((name, day))
        value, reason = _price(row, field, day, as_of)
        if reason:
            return None, f"{label}_{field}_{reason}"
        values.append(value)
    return values, None


def _returns(start, end):
    stock, market = (100 * (b - a) / a for a, b in zip(start, end))
    return {"stock_pct": float(stock), "benchmark_pct": float(market), "excess_pp": float(stock - market)}


def _empty_day(day_no, day, reason):
    return {"day": day_no, "date": day.isoformat() if day else None, "status": "unscored",
            "reason": reason, "stock_pct": None, "benchmark_pct": None, "excess_pp": None,
            "from_open_pct": None}


def _reaction(event, calendar, kinds, prices, actions, eligibility, as_of, benchmark):
    symbol = event["symbol"]
    key = (symbol, event["period_end"])
    released = event.get("released_at")
    fields = {"status": "unscored", "reason": None, "baseline_date": None,
              "session_one": None, "opening_gap": None, "days": [], "first_passage": {"status": "censored", "day": None}}
    result = {**event, **fields}
    if not released:
        result["reason"] = event.get("reason") or "missing_release_time"
        return result
    release = _stamp(released)
    if release > as_of:
        # The cohort slot can exist before the filing does. Do not leak the future filing.
        return {**fields, "symbol": symbol, "period_end": event["period_end"],
                "released_at": None, "reason": "filing_unavailable_as_of"}
    if key not in eligibility or (isinstance(eligibility, Mapping) and eligibility[key] is not True):
        result["reason"] = "dated_eligibility_not_verified"
        return result
    position = bisect_left(calendar, release.date())
    if release.date() in kinds:
        if kinds[release.date()] != "regular":
            result["reason"] = "unsupported_release_session"
            return result
        if OPEN <= release.time() < CLOSE:
            result["reason"] = "in_session_release"
            return result
        position += int(release.time() >= CLOSE)
    if position == 0 or position >= len(calendar):
        result["reason"] = "insufficient_calendar"
        return result
    base, first = calendar[position - 1], calendar[position]
    result.update(baseline_date=base.isoformat(), session_one=first.isoformat())
    if kinds[base] != "regular":
        result["reason"] = "unsupported_baseline_session"
        return result
    baseline, reason = _pair(prices, symbol, benchmark, base, "close", as_of)
    openings = None
    for offset in range(DAYS):
        number = offset + 1
        day = calendar[position + offset] if position + offset < len(calendar) else None
        if not reason:
            if day is None:
                reason = "insufficient_calendar"
            elif as_of < datetime.combine(day, OPEN, IST):
                reason = "session_unavailable_as_of"
            elif kinds[day] != "regular":
                reason = "unsupported_session"
            elif any(base < ex <= day for ex in actions.get(symbol, ())):
                reason = "corporate_action_in_window"
        if not reason and number == 1:
            openings, reason = _pair(prices, symbol, benchmark, day, "open", as_of)
            if not reason:
                result["opening_gap"] = _returns(baseline, openings)
        if not reason:
            closes, reason = _pair(prices, symbol, benchmark, day, "close", as_of)
        if reason:
            result["days"].append(_empty_day(number, day, reason))
            continue
        moves = _returns(baseline, closes)
        result["days"].append({"day": number, "date": day.isoformat(), "status": "scored",
                               "reason": None, **moves, "from_open_pct": _returns(openings, closes)["stock_pct"]})
        if result["first_passage"]["day"] is None and abs(moves["excess_pp"]) >= THRESHOLD_PP:
            result["first_passage"] = {"status": "crossed", "day": number}
    usable = sum(row["status"] == "scored" for row in result["days"])
    if usable == DAYS:
        result["status"] = "complete"
        if result["first_passage"]["day"] is None:
            result["first_passage"]["status"] = "not_reached"
    elif usable or result["opening_gap"] is not None:
        result["status"] = "partial"
    result["reason"] = reason
    return result


def _distribution(rows):
    n = len(rows)
    stock = [r["stock_pct"] for r in rows]
    excess = [r["excess_pp"] for r in rows]
    return {"n": n, "positive": sum(x > 0 for x in stock), "flat": stock.count(0),
            "negative": sum(x < 0 for x in stock),
            "median_stock_pct": median(stock) if n else None,
            "median_abs_stock_pct": median(map(abs, stock)) if n else None,
            "positive_excess": sum(x > 0 for x in excess), "flat_excess": excess.count(0),
            "negative_excess": sum(x < 0 for x in excess), "median_excess_pp": median(excess) if n else None,
            "median_abs_excess_pp": median(map(abs, excess)) if n else None}


def _summary(events):
    crossings = [e["first_passage"]["day"] for e in events if e["first_passage"]["day"] is not None]
    counts = Counter(crossings)
    states = Counter(e["status"] for e in events)
    passage = Counter(e["first_passage"]["status"] for e in events)
    return {"events": len(events), **{s: states[s] for s in ("complete", "partial", "unscored")},
            "opening_gap": _distribution([e["opening_gap"] for e in events if e["opening_gap"] is not None]),
            "horizons": {str(h): _distribution([r for e in events for r in e["days"]
                                                if r["day"] == h and r["status"] == "scored"]) for h in HORIZONS},
            "first_passage": {**{s: passage[s] for s in ("crossed", "not_reached", "censored")},
                              "by_day": {str(h): counts[h] for h in range(1, DAYS + 1)},
                              "median_day_among_crossers": median(crossings) if crossings else None}}


def evaluate_reactions(events, prices, calendar, actions, eligible, as_of, *, benchmark="NIFTY 50"):
    """Score fixed symbol/quarter slots using public release times and unadjusted daily cash prices.

    Calendar must include each actual trading date. Non-regular/uncertain sessions
    are explicitly marked. The caller verifies action coverage and dated eligibility
    for each supplied slot. Price records must have unique symbol/date keys.
    """
    cutoff = _stamp(as_of)
    ordered, kinds = _calendar(calendar)
    quote = {}
    for row in prices:
        key = row["symbol"], _date(row["date"])
        if key in quote and quote[key] != row:
            raise ValueError(f"Conflicting daily prices for {key}.")
        quote[key] = row
    ex_dates = defaultdict(set)
    for row in actions:
        ex_dates[row["symbol"]].add(_date(row["ex_date"]))
    by_slot = {}
    for event in events:
        key = event["symbol"], event["period_end"]
        if key in by_slot:
            raise ValueError(f"Duplicate earnings quarter {key}.")
        by_slot[key] = _reaction(event, ordered, kinds, quote, ex_dates, eligible, cutoff, benchmark)
    rows = [by_slot[key] for key in sorted(by_slot)]
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["symbol"]].append(row)
    return {"rule_version": RULE_VERSION, "as_of": cutoff.isoformat(), "benchmark": benchmark,
            "first_passage_abs_excess_pp": float(THRESHOLD_PP), "events": rows,
            "by_symbol": {s: _summary(g) for s, g in grouped.items()}}
