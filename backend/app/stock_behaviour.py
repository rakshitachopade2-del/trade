"""Same-clock, point-in-time stock descriptions. No provider, ranking or order access."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from fractions import Fraction
from math import ceil, isfinite
from statistics import correlation, median, stdev

from .loader import IST
from .models import Bar
from .relative_moves import close_return_pct, compare_peers
from .sector_pullback import Snapshot, STEP

RULE = "stock-opening-behaviour-v1"
LOOKBACK = 60
MINIMUM = 20


@dataclass(frozen=True, slots=True)
class Release:
    symbol: str
    published_at: datetime
    available_at: datetime
    source: str
    kind: str = "quarterly_results"


@dataclass(frozen=True, slots=True)
class FilingCheck:
    """Verified quarterly filings and explicit per-symbol coverage for one opening."""

    previous_close: datetime
    through: datetime
    checked_at: datetime
    covered: frozenset[str]
    source: str
    releases: tuple[Release, ...] = ()


@dataclass(frozen=True, slots=True)
class Session:
    snapshot: Snapshot
    filings: FilingCheck | None = None
    later: tuple[Bar, ...] = ()


def _ist(value):
    if value.utcoffset() is None:
        raise ValueError("Stock history requires timezone-aware evidence.")
    return value.astimezone(IST)


def _earnings(symbol, check, day, prior, cutoff):
    end = datetime.combine(day, time(9, 30), IST)
    if (not check or not prior or not check.source.strip()
            or _ist(check.previous_close) != datetime.combine(prior, time(15, 30), IST)
            or not end <= _ist(check.through) <= _ist(check.checked_at) <= cutoff):
        return "unknown", None
    evidence = dict(previous_close=check.previous_close.isoformat(), through=check.through.isoformat(),
                    checked_at=check.checked_at.isoformat(), source=check.source)
    incomplete = symbol not in check.covered
    verified = []
    for event in check.releases:
        if (event.symbol != symbol or event.kind != "quarterly_results"
                or _ist(event.available_at) > check.checked_at
                or not check.previous_close <= _ist(event.published_at) <= end):
            continue
        if event.source.strip() and event.available_at >= event.published_at:
            verified.append(event)
        else:
            incomplete = True
    if verified:
        event = min(verified, key=lambda e: (e.published_at, e.available_at, e.source))
        evidence.update(release_source=event.source, published_at=event.published_at.isoformat(),
                        available_at=event.available_at.isoformat())
        return "released", evidence
    return ("unknown" if incomplete else "none_found"), evidence


def _bars(rows, symbol, start, count, cutoff, source):
    """Pick the earliest observable version per boundary. A broken window stays unknown."""
    result = []
    for i in range(count):
        moment = start + i * STEP
        candidates = [r for r in rows if r.symbol == symbol and r.bar_start == moment
                      and r.bar_end <= cutoff and r.available_at <= cutoff]
        if not candidates:
            return None
        b = min(candidates, key=lambda r: r.available_at)
        if (any(r != b and r.available_at == b.available_at for r in candidates)
                or not b.source.strip() or b.source != source or b.bar_end != moment + STEP
                or b.bar_end > b.available_at or type(b.volume) is not int or b.volume <= 0
                or any(type(x) not in (float, int) or not isfinite(x) or x <= 0
                       for x in (b.open, b.high, b.low, b.close))
                or not b.low <= b.open <= b.high or not b.low <= b.close <= b.high):
            return None
        result.append(b)
    return result


def _opening(snapshot):
    stamp = _ist(snapshot.as_of)
    start = datetime.combine(stamp.date(), time(9, 15), IST)
    if (not time(9, 30) <= stamp.time() <= time(9, 34)
            or not snapshot.actions_source.strip() or _ist(snapshot.actions_at).date() != start.date()
            or snapshot.actions_at > stamp):
        raise ValueError("A timely opening snapshot and dated ex-date check are required.")
    seen, stocks = set(), {}
    for stock in snapshot.stocks:
        info, member = stock.instrument, stock.listing
        name = info.symbol
        if not name or name != member.symbol or name in seen:
            raise ValueError("Missing, conflicting or duplicate stock identity.")
        seen.add(name)
        if (name in snapshot.ex_dates or info.kind != "underlying" or not info.source.strip() or not member.source.strip()
                or member.status != "eligible" or max(member.available_at, info.available_at) > stamp
                or member.effective_from > start or (member.effective_to and member.effective_to <= stamp)):
            continue
        sources = {b.source for b in stock.bars if b.symbol == name and start <= b.bar_start < start + 3 * STEP
                   and b.bar_end <= stamp and b.available_at <= stamp}
        if len(sources) != 1:
            continue
        bars = _bars(stock.bars, name, start, 3, stamp, next(iter(sources)))
        if bars:
            stocks[name] = (info, close_return_pct(bars[0].open, bars[-1].close), bars, member)
    return stocks


def _observation(symbol, session, stocks, prior):
    if symbol not in stocks:
        return None
    info, move, bars, member = stocks[symbol]
    sector = info.sector.strip()
    group = {key: val for key, (other, val, _, _) in stocks.items()
             if sector.casefold() not in ("", "unknown") and other.sector.strip() == sector}
    _, peer, gap, peers = compare_peers(group, symbol)
    stamp = _ist(session.snapshot.as_of)
    status, filings = _earnings(symbol, session.filings, stamp.date(), prior, stamp)
    return dict(session=stamp.date().isoformat(), as_of=stamp.isoformat(), move_pct=float(move),
                peer_move_pct=float(peer) if peer is not None else None, peer_count=len(peers),
                gap_pp=float(gap) if gap is not None else None, earnings=status, source=bars[0].source,
                received_at=max(b.available_at for b in bars).isoformat(),
                peers=sorted(peers), sector=sector, instrument_source=info.source,
                listing_source=member.source, listing_available_at=member.available_at.isoformat(),
                actions_source=session.snapshot.actions_source, actions_at=session.snapshot.actions_at.isoformat(),
                filings=filings)


def _change(bars):
    """Exact price ratios avoid rounding a recurring decimal across a matching boundary."""
    return Fraction(str(bars[-1].close)) / Fraction(str(bars[0].open)) - 1


def _follow(symbol, session, observation):
    start = datetime.combine(_ist(session.snapshot.as_of).date(), time(9, 35), IST)
    bars = _bars(session.later, symbol, start, 6, start + 7 * STEP, observation["source"])
    if not bars:
        return "missing"
    move = close_return_pct(bars[0].open, bars[-1].close)
    observation["later_window"] = dict(start=start.isoformat(), end=bars[-1].bar_end.isoformat(),
                                       source=bars[0].source, move_pct=float(move),
                                       received_at=max(b.available_at for b in bars).isoformat())
    if abs(move) < Decimal("0.25"):
        return "flat"
    return "continued" if float(move) * observation["move_pct"] > 0 else "reversed"


def _summary(current, rows, outcomes):
    absolute = [abs(r["move_pct"]) for r in rows]
    magnitude = abs(current["move_pct"])
    n = len(rows)
    enough = n >= MINIMUM
    p90 = sorted(absolute)[ceil(n * 0.90) - 1] if enough else None
    pairs = [(r["move_pct"], r["peer_move_pct"]) for r in rows if r["peer_move_pct"] is not None]
    corr = None
    if len(pairs) >= MINIMUM:
        stock, peer = zip(*pairs)
        if len(set(stock)) > 1 and len(set(peer)) > 1:
            corr = correlation(stock, peer)
    history = dict(planned=LOOKBACK, observed=n, median_abs_pct=median(absolute) if enough else None,
                   p90_abs_pct=p90, std_pct=stdev(r["move_pct"] for r in rows) if enough else None,
                   at_least_current=sum(m >= magnitude for m in absolute),
                   unusual=magnitude > p90 if enough else None, abs_moves_pct=absolute,
                   paired=len(pairs), correlation=corr)
    similar = dict(matched=sum(outcomes.values()), measured=sum(outcomes.values()) - outcomes["missing"],
                   reversed=outcomes["reversed"], continued=outcomes["continued"], flat=outcomes["flat"],
                   from_pct=magnitude * 0.75, to_pct=magnitude * 1.25)
    groups = {key: [abs(r["move_pct"]) for r in rows if r["earnings"] == key]
              for key in ("released", "none_found", "unknown")}
    earnings = {key: len(values) for key, values in groups.items()}
    earnings.update(release_median_abs_pct=median(groups["released"]) if groups["released"] else None,
                    other_median_abs_pct=median(groups["none_found"]) if groups["none_found"] else None)
    return dict(current=current, history=history, similar=similar, earnings=earnings)


def profiles(symbols, calendar: tuple[date, ...], observations, *, as_of, calendar_source):
    """Use only the prior 60 planned sessions and today's opening. Never read today's later prices."""
    cutoff = _ist(as_of)
    if (len(calendar) != LOOKBACK + 1 or tuple(sorted(set(calendar))) != calendar
            or calendar[-1] != cutoff.date() or not calendar_source.strip()):
        raise ValueError("Provide 60 prior sessions and today's date in chronological order.")
    days = {}
    for obs in observations:
        stamp = _ist(obs.snapshot.as_of)
        if stamp > cutoff or stamp.date() not in calendar:
            continue
        if stamp.date() in days:
            raise ValueError("Duplicate opening snapshot.")
        days[stamp.date()] = (obs, _opening(obs.snapshot))
    if calendar[-1] not in days:
        raise ValueError("Current opening evidence is unavailable.")
    today, current_stocks = days[calendar[-1]]
    output = []
    for symbol in symbols:
        current = _observation(symbol, today, current_stocks, calendar[-2])
        if current is None:
            raise ValueError(f"Current opening or eligibility unavailable for {symbol}.")
        info = current_stocks[symbol][0]
        now = _change(current_stocks[symbol][2])
        rows, outcomes = [], Counter()
        for i, day in enumerate(calendar[:-1]):
            if day not in days:
                continue
            session, stocks = days[day]
            row = _observation(symbol, session, stocks, calendar[i - 1] if i else None)
            if row is None:
                continue
            move = _change(stocks[symbol][2])
            if move * now > 0 and 3 * abs(now) <= 4 * abs(move) <= 5 * abs(now):
                row["follow"] = _follow(symbol, session, row)
                outcomes[row["follow"]] += 1
            rows.append(row)
        output.append(dict(symbol=symbol, name=info.name, sector=info.sector, as_of=cutoff.isoformat(),
                           rule=RULE, calendar_source=calendar_source, from_session=calendar[0].isoformat(),
                           through_session=calendar[-2].isoformat(), observations=rows,
                           **_summary(current, rows, outcomes)))
    return output
