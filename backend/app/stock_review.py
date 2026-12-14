"""Read a chosen eligible stock from a single published scan, independent of rank."""

from contextlib import closing
import csv
from datetime import date, datetime, time
from decimal import Decimal
import json
import math
import sqlite3
from statistics import mean, median

from fastapi import APIRouter, HTTPException

from . import exchange_brief, live_scanner as live, sector_data, sector_moves
from .chart_context import live_chart_context
from .ideas.evidence import bollinger, cutler_rsi
from .kite_capture_data import CASH_FEED, ELIGIBILITY_SOURCE, INTERVAL, continuous_close
from .live_relative import reference_window, unknown_market
from .live_session_recheck import verified_rows
from .loader import IST, parse_timestamp
from .move_catalyst import assess_catalyst
from .relative_moves import MIN_PEERS, RETURN_BARS, THRESHOLD_PP, close_return_pct
from .workspace_catalysts import review_scan

router = APIRouter(prefix="/api/workspace/stock-review")
RULE = "chosen-stock-review-v1"
READ_ERRORS = (OSError, sqlite3.Error, ValueError, KeyError, TypeError, csv.Error, OverflowError)


def clock():
    return datetime.now(IST)


def issuer_names(day, observed):
    """Only read a previously captured issuer master. Eligibility always comes from Kite."""
    try:
        row = live.read_row(exchange_brief.database(), "catalyst_rosters",
                            "SELECT observed_at,data FROM catalyst_rosters WHERE day=?", (day,))
        if row:
            data = json.loads(row[1])
            stamp = parse_timestamp(row[0])
            if (stamp.date().isoformat() == day and stamp <= observed and
                    stamp == parse_timestamp(data["observed_at"]) and isinstance(data["names"], dict)):
                names = {s: name.strip() for s, name in data["names"].items() if isinstance(name, str)}
                return names, row[0], data.get("name_master_url")
    except READ_ERRORS:
        pass
    return {}, None, None


def classification(observed):
    try:
        return sector_data.roster_at(live.DATABASE, observed) or {}
    except READ_ERRORS:
        return {}


def calendar(symbol, observed):
    try:
        brief = exchange_brief.read_brief(now=observed)
        through = parse_timestamp(brief["as_of"]) if brief["as_of"] else None
        if through and through > observed:
            raise ValueError("Late earnings source")
        events = []
        if through and brief["status"] in {"ready", "partial"}:
            for event in brief["events"]:
                if event["symbol"] == symbol and parse_timestamp(event["available_at"]) <= through:
                    events.append({key: event[key] for key in ("status", "event_date", "source_url", "available_at")})
    except READ_ERRORS:
        brief, events = dict(exchange_brief.base(observed), status="unavailable"), []
    return dict(earningsAt=brief["as_of"], earningsStatus=brief["status"], earningsRule=brief["rule_version"],
                earningsWindow=[brief["window_start"], brief["window_end"]], events=events)


def index_window(market, end, observed):
    try:
        if (market.get("status") == "observed" and parse_timestamp(market["bar_end"]) == end
                and end <= parse_timestamp(market["available_at"]) <= observed
                and parse_timestamp(market["period_start"]) == end - RETURN_BARS * INTERVAL
                and all(math.isfinite(market[k]) and market[k] > 0 for k in ("first_close", "last_close"))):
            return dict(market, return_pct=float(close_return_pct(market["first_close"], market["last_close"])))
    except READ_ERRORS:
        pass
    return unknown_market()


def evidence(scan, symbol, candles, market):
    """Use the same catalyst checks as the two live screens, limited to this stock."""
    item = {"symbol": symbol, "bars": candles}
    try:
        review = review_scan({**scan, "ranked": [item], "relative_moves": {"market": market}},
                             path=exchange_brief.database())["ranked"][0]["catalyst"]
    except READ_ERRORS:
        # A damaged news record must not obscure independent price evidence.
        end = parse_timestamp(scan["bar_end"])
        review = assess_catalyst(symbol, end - RETURN_BARS * INTERVAL, end, parse_timestamp(scan["as_of"]),
                                 None, [], [])
    context = review["news_context"]
    lead = context.get("lead") or {}
    checks = [dict(name=c["source_label"], state=c["status"], at=c.get("checked_at")) for c in review["coverage"]]
    news = dict(news=context["label"], explanation=context["explanation"], impact=context["impact"],
                coverage=review["coverage_status"], title=lead.get("title"), url=lead.get("url"),
                newsAt=lead.get("first_seen_at"), publishedAt=lead.get("published_at"))
    return news, {"newsRule": review["rule_version"], "sourceChecks": checks,
                  "newsCheckedAt": max((c["at"] for c in checks if c["at"]), default=None)}


def rank(symbol, rows):
    return next((i for i, row in enumerate(rows, 1) if row["symbol"] == symbol), None)


def chart_reason(s):
    if s["last"] is None:
        return "The saved capture lacks a verified sequence of completed candles."
    if s["rule"] == "known_ex_date":
        return "An ex-date makes a comparison with the previous range unreliable."
    if s["low"] is None:
        return "The prior range could not be verified for this capture."
    if s["chart"]:
        return f"Ranked #{s['chart']} on the level shortlist."
    if s["rule"] == "qualified":
        return "Passed the level test, outside the first five."
    if len(s["closes"]) < 20:
        return "The level screen needs 20 completed five-minute candles."
    low, high, close = s["low"], s["high"], s["last"]
    if close < low or close > high:
        where = f"below the prior low of ₹{low:.2f}" if close < low else f"above the prior high of ₹{high:.2f}"
        return f"Already {where}. The screen requires an approach from inside the previous range."
    if high == low:
        return "The prior range has no width."
    low, high, close = (Decimal(str(value)) for value in (low, high, close))
    if 4 * min(close - low, high - close) > high - low:
        return "The closest level is more than 25% of the prior range away."
    return "The last candle did not move toward the nearest level."


def sector_reason(s):
    if s["large"]:
        return f"Ranked #{s['large']} by absolute gap from the sector mean."
    if s["gap"] is None:
        if s["returns"][1] is None:
            return "A complete rolling 30-minute window is unavailable."
        if not s["sector"]:
            return "No verified sector was available for this stock at the scan."
        if s["rule"] == "known_ex_date":
            return "The sector screen excludes stocks with a known ex-date."
        return f"The sector screen needs a valid price window and at least {MIN_PEERS} comparable peers."
    if abs(s["gap"]) >= THRESHOLD_PP:
        return "Passed the sector gap test, outside the first five."
    return f"The 30-minute gap was {s['gap']:+.2f} pp. The list requires at least {THRESHOLD_PP} pp in either direction."


def peer_stats(symbol, sector, sectors, values):
    if symbol not in values:
        return [], [None, None]
    peers = sorted(k for k in values if k != symbol and sector and sectors.get(k) == sector)
    if len(peers) < MIN_PEERS:
        return peers, [None, None]
    changes = [values[k] for k in peers]
    return peers, [float(mean(changes)), float(median(changes))]


def previous_session(scan, observed):
    """The Nifty session proves the previous date, but individual stocks can close earlier."""
    try:
        reference = scan["previous_session_evidence"]
        day = date.fromisoformat(reference["session_date"])
        end = datetime.combine(day, time(15, 30), IST)
        if (reference["session_date"] == scan["previous_session"] and day < observed.date()
                and reference["completed_bars"] == 75 and end <= parse_timestamp(reference["available_at"]) <= observed
                and parse_timestamp(reference["first_start"]) == datetime.combine(day, time(9, 15), IST)
                and parse_timestamp(reference["last_end"]) == end):
            return reference
    except READ_ERRORS:
        pass
    return None


def prior_bars(db, symbol, token, reference, receipt):
    day = date.fromisoformat(reference["session_date"])
    if parse_timestamp(reference["available_at"]) > receipt:
        return [], None
    basis = reference.get("stock_cas")
    member = None
    if basis and basis["trade_date"] == day.isoformat() and parse_timestamp(basis["observed_at"]) <= receipt:
        if symbol in basis["members"]:
            member = True
        elif symbol in basis.get("ineligible_members", ()):
            member = False
    close = continuous_close(day, cas_eligible=member)
    if close is None:
        return [], None
    rows, at = verified_rows(db, symbol, token, day, datetime.combine(day, close, IST), receipt)
    if not rows:
        return [], None
    known = max(at, parse_timestamp(reference["available_at"]))
    if member is not None:
        known = max(known, parse_timestamp(basis["observed_at"]))
    return rows, known.isoformat()


def price_review(db, scan, symbol, tokens, end, observed, sectors, market, actions):
    raw = db.execute("SELECT prices, receipts FROM workspace_scans WHERE as_of=? AND bar_end=?",
                     (scan["as_of"], scan["bar_end"])).fetchone()
    prices, receipts = map(json.loads, raw)
    relative = scan.get("relative_moves") or {}
    members = set(relative.get("peer_symbols", []))
    sector = sectors.get(symbol)
    reference = previous_session(scan, observed) if actions["status"] == "checked" else None
    excluded = set(actions["symbols"])
    session, session_end, rolling = {}, {}, {}
    rows, prior, prior_at, seen = [], [], None, None
    # Only the chosen name and its sector need earlier candles. Recompute the
    # rolling list across all sectors before taking the top five.
    for key, token in tokens.items():
        if key not in receipts or key not in prices:
            continue
        receipt = parse_timestamp(receipts[key])
        if not end <= receipt <= observed:
            continue
        batch, _ = verified_rows(db, key, token, end.date(), end, receipt)
        if not batch or batch[-1][5] != prices[key]:
            continue
        if key == symbol:
            rows, seen = batch, receipts[key]
        if key in excluded or scan["coverage"][key] not in {"qualified", "outside_rule", "warming_up"}:
            continue
        if key in members and reference_window(batch, end):
            rolling[key] = close_return_pct(batch[-1 - RETURN_BARS][5], batch[-1][5])
        if key != symbol and (not sector or sector != sectors.get(key)):
            continue
        if not reference:
            continue
        old, old_at = prior_bars(db, key, token, reference, receipt)
        if old:
            session[key] = close_return_pct(old[-1][5], batch[-1][5])
            session_end[key] = old[-1][1]
            if key == symbol:
                prior, prior_at = old, old_at

    # Before December 2026 the final continuous bar can differ even on the same date.
    session = {k: v for k, v in session.items() if session_end[k] == session_end.get(symbol)}
    metrics, ranked = sector_moves.sector_comparisons(rolling, sectors, market)
    peers, rolling_stats = peer_stats(symbol, sector, sectors, rolling)
    session_peers, session_stats = peer_stats(symbol, sector, sectors, session)
    frames = []
    if rows:
        # Passing no new session evidence is essential for a read-only connection.
        frames = live_chart_context(db, {symbol}, {symbol: (tokens[symbol], rows)}, None,
                                    end, parse_timestamp(seen))[symbol]
    candles = [dict(bar, volume=row[6]) for bar, row in zip(live.chart_bars(rows, seen), rows)]
    closes = [row[5] for row in rows]
    first = closes[-1 - RETURN_BARS] if reference_window(rows, end) else None
    stock = dict(
        symbol=symbol, sector=sector, peers=peers, sessionPeers=session_peers, received=seen,
        last=closes[-1] if rows else None, opening=rows[0][2] if rows else None, closes=closes,
        min=min((row[4] for row in rows), default=None), max=max((row[3] for row in rows), default=None),
        prior=prior[-1][5] if prior else None, priorAt=prior_at, start=first, candles=candles,
        low=min((row[4] for row in prior), default=None), high=max((row[3] for row in prior), default=None),
        returns=[float(session[symbol]) if symbol in session else None,
                 float(close_return_pct(first, closes[-1])) if first is not None else None],
        group=[session_stats, rolling_stats], gap=metrics.get(symbol, {}).get("sector_excess_pp"),
        rsi=cutler_rsi(closes), bb=bollinger(closes),
        tf=[dict(label=t["label"], end=t["bar_end"], pct=t["return_pct"], availableAt=t["available_at"],
                 rule=t.get("rule_version"), reason=t["reason"]) for t in frames],
        chart=rank(symbol, scan["ranked"]) if prior else None, large=rank(symbol, ranked),
        niftyRank=rank(symbol, relative.get("market_outliers", [])) if rows and market["status"] == "observed" else None,
        rule=scan["coverage"][symbol],
    )
    stock.update(chartReason=chart_reason(stock), sectorReason=sector_reason(stock))
    return stock


def review(symbol, as_of):
    now = clock()
    try:
        through = parse_timestamp(as_of) if as_of is not None else now
        if through > now:
            raise ValueError("The requested time is in the future.")
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    scan = live.latest_scan(live.DATABASE, through)
    previous_capture = None
    if scan["session_date"] != through.date().isoformat():
        # Offer an explicit replay link before the first scan of the day.
        # Never silently substitute yesterday's prices or eligibility.
        if as_of is None and scan["as_of"]:
            previous_capture = scan["as_of"]
        scan = live.empty_snapshot()
    result = dict(at=scan["as_of"], end=scan["bar_end"], session=scan["session_date"],
                  active=scan.get("universe_observed_at"), namesAt=None, namesReference=None,
                  source=scan["source"], rule=scan["rule_version"], state=scan["state"],
                  freshness=live.chart_freshness(scan, now) if as_of is None else None, data=[])
    if not scan["as_of"]:
        if symbol is not None:
            raise HTTPException(404, detail="No completed scan for this session.")
        result["previousCapture"] = previous_capture
        return result
    observed = parse_timestamp((scan.get("replay_origin") or {}).get("source_as_of", scan["as_of"]))
    end, active = parse_timestamp(scan["bar_end"]), parse_timestamp(scan["universe_observed_at"])
    if (scan["source"] != CASH_FEED or not active.date() == end.date() == observed.date() == through.date()
            or not (active <= observed and end <= observed <= parse_timestamp(scan["as_of"]) <= through)):
        raise ValueError("Invalid observation identity.")
    master = live.read_row(live.DATABASE, "universe_snapshots",
                           "SELECT members_json FROM universe_snapshots WHERE observed_at=? AND session_date=? AND source=?",
                           (scan["universe_observed_at"], scan["session_date"], ELIGIBILITY_SOURCE))
    tokens = json.loads(master[0]) if master else None
    if not isinstance(tokens, dict) or set(tokens) != set(scan["coverage"]):
        raise ValueError("The dated universe does not match this scan.")
    names, result["namesAt"], result["namesReference"] = issuer_names(scan["session_date"], observed)
    if symbol is None:
        result["data"] = [dict(symbol=k, name=names.get(k) or k) for k in sorted(tokens)]
        return result
    symbol = symbol.strip().upper()
    if symbol not in tokens:
        raise HTTPException(404, detail="This symbol is outside the dated stock-options universe.")
    roster = classification(observed)
    relative = scan.get("relative_moves") or {}
    market = index_window(relative.get("market") or {}, end, observed)
    actions = scan["corporate_actions"]
    checked = parse_timestamp(actions["observed_at"])
    if checked.date() != observed.date() or checked > observed:
        raise ValueError("Corporate action observation is outside the scan session.")
    with closing(sqlite3.connect(live.DATABASE.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        stock = price_review(db, scan, symbol, tokens, end, observed, roster.get("sectors", {}), market, actions)
    news, checks = evidence(scan, symbol, stock["candles"], market)
    stock.update(name=names.get(symbol) or symbol, **news)
    result.update(data=stock, previousSession=scan.get("previous_session"), bars=len(stock["candles"]),
                  evidenceAt=observed.isoformat(), universeSource=ELIGIBILITY_SOURCE, niftySource=market.get("source"),
                  nifty=market["return_pct"], niftyAt=market.get("available_at"),
                  classification=roster.get("as_of"), groupRule=sector_moves.RULE, reference=sector_data.SOURCE_URL,
                  actionsStatus=actions["status"], actionsAt=actions["observed_at"],
                  exDate=symbol in actions["symbols"] if actions["status"] == "checked" else None,
                  reviewRule=RULE, **checks, **calendar(symbol, observed))
    result["analyzedAt"] = live.timestamp(clock())
    return result


def read(symbol, as_of):
    try:
        return review(symbol, as_of)
    except READ_ERRORS:
        raise HTTPException(503, detail="The saved stock inputs could not be verified.") from None


@router.get("")
def stock_list(as_of: str | None = None):
    return read(None, as_of)


@router.get("/{symbol}")
def stock_review(symbol: str, as_of: str | None = None):
    return read(symbol, as_of)
