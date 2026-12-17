"""Explain a frozen opening observation. No data collection, scoring or order access."""

from datetime import datetime, time, timedelta
from math import isfinite

from . import market_conditions, opening_news, sector_pullback, stock_behaviour
from .ideas.evidence import bollinger, cutler_rsi
from .loader import IST
from .relative_moves import close_return_pct
from .sector_pullback import Review, STEP

RULE = "combined-opening-review-v1"
TECHNICAL_RULE = "first-20-closes-v1"


def _member(symbol, decision):
    """Require attributable positive-volume candles for the whole comparison group."""
    for snapshot, count in ((decision.shortlist.snapshot, 2), (decision.snapshot, 3)):
        verified = sector_pullback._verified(snapshot, count)
        if symbol not in verified:
            raise ValueError("An eligible underlying is required at both checkpoints.")
        if not snapshot.actions_source.strip():
            raise ValueError("Missing corporate action source.")
        for member in verified.values():
            if (not member.instrument.source.strip() or not member.listing.source.strip()
                    or any(not bar.source.strip() or type(bar.volume) is not int
                           or any(type(v) not in (float, int) for v in (bar.open, bar.high, bar.low, bar.close))
                           for bar in member.bars)):
                raise ValueError("Invalid opening evidence for a stock or peer.")
    return verified[symbol]


def _news_checks(checks, at):
    """Fail closed on conflicting simultaneous receipts, regardless of input order."""
    known = {}
    for check in checks:
        stamp = opening_news._time(check.get("checked_at"))
        if stamp is None or stamp > at:
            continue
        key = check.get("source"), stamp
        if key in known and known[key] != check:
            raise ValueError("Conflicting news checks for the same source and time.")
        known[key] = check
    return list(known.values())


def _level(symbol, prior, previous, bars, at):
    """Use only a completed aggregate for the immediately preceding planned session."""
    start = datetime.combine(previous, time(9, 15), IST)
    end = datetime.combine(previous, time(15, 30), IST)
    candidates = [b for b in prior if b.symbol == symbol and b.bar_start == start
                  and b.bar_end == end and end <= b.available_at <= at]
    if not candidates:
        return None
    first = min(candidates, key=lambda b: b.available_at)
    if (any(b != first and b.available_at == first.available_at for b in candidates)
            or not first.source.strip() or type(first.volume) is not int or first.volume <= 0
            or any(type(x) not in (int, float) or not isfinite(x) or x <= 0
                   for x in (first.open, first.high, first.low, first.close))
            or not first.low <= first.open <= first.high or not first.low <= first.close <= first.high
            or first.low >= first.high):
        return None
    opening, second, third = bars[0].open, bars[1].close, bars[2].close
    rising = second > opening
    price = first.high if rising else first.low
    state = "unresolved"
    if first.low < opening < first.high and (second > first.high if rising else second < first.low):
        if first.low < third < first.high:
            state = "rejected"
        elif (third > second if rising else third < second):
            state = "held"
    return dict(side="resistance" if rising else "support", state=state, price=price,
                move_pct=float(close_return_pct(opening, price)), end=end.isoformat(),
                available_at=first.available_at.isoformat(), source=first.source)


def _explain(stock, market, history, level, news):
    """Each condition has a role. No votes, fitted weights or probability estimates."""
    blockers = []
    if stock["gap_pp"] is None:
        blockers.append("The original sector comparison needs at least three other stocks with complete prices.")
    elif not stock["selected"]:
        blockers.append("This stock missed the initial five places. Each sector gets at most one place and needs a 1 pp gap in the direction of the move.")
    elif stock["path_pct"][2] * stock["move_pct"] <= 0:
        blockers.append("The move has already returned to or crossed the opening price.")

    if level is None:
        blockers.append("The previous session’s high and low could not be verified.")
    elif level["state"] == "unresolved":
        blockers.append("The closes do not show a clear break followed by a return inside the range or a further extension.")
    if history["unusual"] is None:
        blockers.append(f'Only {history["observed"]} earlier openings are available. At least {stock_behaviour.MINIMUM} are needed.')
    elif not history["unusual"]:
        blockers.append("This move is within the stock’s usual range for the first 15 minutes.")
    if news["kind"] == "specific":
        blockers.append("A company event may have changed expectations. Its impact on the price is unknown.")
    elif news["kind"] == "uncertain":
        blockers.append("The company report needs verification before interpreting the price pattern.")
    if news["coverage"] != "complete":
        blockers.append("The news search has gaps. An unseen announcement could change the interpretation.")
    if market["direction"] == "unknown":
        blockers.append("The index has no complete opening path at this checkpoint.")
    if blockers:
        if news["kind"] in {"specific", "uncertain"}:
            check = "Read the original filing and check when the market could first have seen it."
        elif news["coverage"] != "complete":
            check = "Check company filings and missing feeds separately before attributing the move."
        elif history["unusual"] is not True:
            check = "Compare more openings at the same time of day before treating this move as exceptional."
        else:
            check = "Review the missing evidence or wait for another clear test of the previous range."
        return "wait", blockers, check

    peer = stock["peer_move_pct"]
    if level["state"] == "rejected":
        if not stock["confirmed"]:
            blockers.append("The price came back inside, but the original sector gap did not narrow while staying on the same side.")
        if abs(peer) >= 0.5 or market["direction"] != "sideways":
            blockers.append("A reversal needs a quiet index and a sector move smaller than 0.50% in either direction.")
        if not blockers:
            return "reversal", [
                f'The stock closed beyond {level["side"]} at 09:25 and back inside the previous range at 09:30.',
                "The price turned and the gap to the same peers narrowed. The sector and index were quiet.",
                "The move still exceeds the stock’s own 90th percentile. The checked feeds offer no clear company explanation.",
            ], "A close back beyond the same level or a widening sector gap would weaken the reversal case."
    else:
        sign = 1 if level["side"] == "resistance" else -1
        if sign * stock["gap_pp"] <= sign * stock["initial_gap_pp"]:
            blockers.append("Price moved further beyond the level, but the gap to the original peers did not widen.")
        if sign * peer < 0.5 or 3 * stock["peers_aligned"] < 2 * stock["peer_count"]:
            blockers.append("The sector lacks a 0.50% move in the same direction with at least two thirds of peers participating.")
        if market["direction"] != ("uptrend" if sign > 0 else "downtrend"):
            blockers.append("The index trend does not support the direction of the break.")
        if not blockers:
            return "continuation", [
                f'The stock closed beyond {level["side"]} at 09:25 and moved further beyond it by 09:30.',
                "The sector and index moved in the same direction. The stock extended its gap to the same peers.",
                "This opening exceeds the stock’s own 90th percentile. The checked feeds offer no clear company explanation.",
            ], "A close inside the previous range or a loss of sector support would weaken the continuation case."
    return "wait", blockers, "Check the next completed close against the level and compare the same peers again."


def assess(symbol: str, decision: Review, refs: market_conditions.References, *,
           calendar, calendar_source, history, prior, items, checks):
    """Use the actual two snapshots and prior sessions. Never accept a caller's precomputed verdict."""
    snapshot = decision.snapshot
    at = snapshot.as_of.astimezone(IST)
    conditions = market_conditions.classify(decision, refs)
    stock = next((r for r in conditions["stocks"] if r["symbol"] == symbol), None)
    if not stock:
        raise ValueError("A stable eligible underlying is required at both checkpoints.")
    member = _member(symbol, decision)
    # Only earlier opening snapshots contribute. No earnings labels or follow-through paths
    # from other studies are carried over, even if attached to a supplied Session.
    sessions = [stock_behaviour.Session(s.snapshot) for s in history
                if stock_behaviour._ist(s.snapshot.as_of).date() < at.date()]
    sessions.append(stock_behaviour.Session(snapshot))
    profile, = stock_behaviour.profiles([symbol], calendar, sessions, as_of=at,
                                        calendar_source=calendar_source)
    level = _level(symbol, prior, calendar[-2], member.bars, at)
    row = dict(symbol=symbol, start=member.bars[0].bar_start.isoformat(),
               sector_excess_pp=stock["gap_pp"], sector_peer_count=stock["peer_count"])
    news = opening_news.note(row, member.bars[-1].bar_end, at, items, _news_checks(checks, at))
    market = conditions["market"]
    history_stats = {k: profile["history"][k] for k in
                     ("observed", "planned", "unusual", "median_abs_pct", "p90_abs_pct")}
    verdict, reasons, next_check = _explain(stock, market, history_stats, level, news)
    sources = set(conditions["sources"]) | {calendar_source}
    if level:
        sources.add(level["source"])
    for obs in profile["observations"]:
        sources.update(obs[k] for k in ("source", "instrument_source", "listing_source", "actions_source"))
    # The profile may see new members at 09:31. Publish only the original peer comparison.
    current = {key: profile["current"][key] for key in
               ("received_at", "listing_available_at", "actions_at", "source", "listing_source",
                "actions_source", "instrument_source")}
    stock["close"] = member.bars[-1].close
    stock["frozen_peers"] = next((list(p.peers) for p in decision.shortlist.picks if p.symbol == symbol), None)
    return dict(symbol=symbol, name=profile["name"], sector=stock["sector"], rule=RULE,
                rules=[conditions["selector"], conditions["rule"], profile["rule"],
                       opening_news.RULE, opening_news.classifier.RULE_VERSION],
                as_of=conditions["as_of"], selected_at=conditions["selected_at"], sources=sorted(sources),
                from_session=profile["from_session"], through_session=profile["through_session"],
                current=current, stock=stock, market=market, history=history_stats,
                level=level, news=news, verdict=verdict, reasons=reasons, next_check=next_check)


def technical_check(symbol: str, decision: Review, additional):
    """Separate 10:56 observation from 20 same-session candles. No feedback into assess()."""
    if decision != sector_pullback.review(decision.shortlist, decision.snapshot):
        raise ValueError("Inconsistent opening review.")
    stock = _member(symbol, decision)
    opening = stock.bars[0].bar_start
    at = opening + 20 * STEP + timedelta(minutes=1)
    result = dict(as_of=at.isoformat(), rule=TECHNICAL_RULE, indicators=None, received_at=None, source=None)
    if stock.listing.effective_to and stock.listing.effective_to <= at:
        return result
    source = stock.bars[0].source
    rows = stock_behaviour._bars((*stock.bars, *additional), symbol, opening, 20, at, source)
    if not rows or tuple(rows[:3]) != stock.bars:
        return result
    closes = [b.close for b in rows]
    bands = bollinger(closes)
    result.update(source=source, received_at=max(b.available_at for b in rows).isoformat(),
                  indicators=dict(close=closes[-1], rsi=cutler_rsi(closes),
                                  lower_band=bands["lower"], upper_band=bands["upper"]))
    return result
