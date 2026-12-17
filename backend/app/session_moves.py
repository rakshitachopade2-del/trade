"""Opening and sector comparisons over the current in-memory scanner round only."""

from datetime import date, datetime, time

from . import live_scanner, opening_moves, sector_data, sector_moves
from .kite_capture_data import CASH_FEED, INTERVAL, completed_rows, continuous_close
from .kite_check import CheckError
from .live_relative import reference_window
from .loader import IST, parse_timestamp
from .relative_moves import close_return_pct
from .stock_review import previous_session


def _complete(rows, end):
    """Only the consecutive, normalized regular-session rows through this cutoff."""
    start = datetime.combine(end.date(), time(9, 15), IST)
    if not rows or len(rows) * INTERVAL != end - start:
        return False
    try:
        raw = [[r[0], *r[2:]] for r in rows]
        return completed_rows(raw, end.date(), end) == list(map(tuple, rows))
    except (CheckError, IndexError, TypeError, ValueError):
        return False


def _prior(symbol, token, reference, batch, receipt):
    if not reference or not batch:
        return []
    prior_token, stamp, rows = batch
    day = date.fromisoformat(reference["session_date"])
    known = parse_timestamp(stamp)
    if prior_token != token or not parse_timestamp(reference["available_at"]) <= known <= receipt:
        return []
    cas = reference.get("stock_cas")
    member = None
    if cas and cas["trade_date"] == day.isoformat() and parse_timestamp(cas["observed_at"]) <= known:
        if symbol in cas["members"]:
            member = True
        elif symbol in cas.get("ineligible_members", ()):
            member = False
    close = continuous_close(day, cas_eligible=member)
    return rows if close and _complete(rows, datetime.combine(day, close, IST)) else []


def _sectors(relative, stocks, roster, end):
    changes = {}
    for symbol in relative["peer_symbols"]:
        window = reference_window(stocks[symbol]["rows"], end) if symbol in stocks else None
        if window:
            changes[symbol] = close_return_pct(window[0][5], window[-1][5])
    metrics, top = sector_moves.sector_comparisons(changes, roster.get("sectors", {}), relative["market"])
    for row in top:
        stock = stocks[row["symbol"]]
        row["bars"] = live_scanner.chart_bars(stock["rows"], stock["receipt"])
        prior = stock["prior"]
        if prior:
            resistance = row["sector_excess_pp"] > 0
            row.update(direction="resistance" if resistance else "support",
                       level=max(r[3] for r in prior) if resistance else min(r[4] for r in prior),
                       previous_session=parse_timestamp(prior[0][0]).date().isoformat())
    total = relative["peer_universe_size"]
    count = sum(r["sector_excess_pp"] is not None for r in metrics.values())
    message = "Each stock needs at least three other measured stocks in the same broad sector."
    if not total:
        message = "Waiting for complete 30-minute stock moves."
    elif not roster:
        message = "No verified sector list was available at this scan."
    relative["sector_coverage"] = dict(
        rule_version=sector_moves.RULE, source_url=sector_data.SOURCE_URL, as_of=roster.get("as_of"),
        source_sha256=roster.get("source_sha256"), compared=count, total=total, message=message,
        status="unavailable" if not count else "available" if count == total else "partial")
    relative["sector_outliers"] = top
    missing = dict(sector=None, sector_peer_count=None, sector_return_pct=None, sector_excess_pp=None)
    relative["market_outliers"] = [{**r, **metrics.get(r["symbol"], missing)}
                                   for r in relative["market_outliers"] if r["symbol"] in changes]


def enrich(scan, *, batches, receipts, priors, roster, first_15=None):
    """Add the sector overlay and return opening windows. Priors are (token, receipt, rows).

    The caller supplies the previously returned first_15 window for this session.
    A late start measures only the original three candles at the actual receipt time.
    """
    end, observed = parse_timestamp(scan["bar_end"]), parse_timestamp(scan["as_of"])
    membership = parse_timestamp(scan["universe_observed_at"])
    actions = scan["corporate_actions"]
    checked = parse_timestamp(actions["observed_at"])
    if (scan["session_date"] != end.date().isoformat() or end.date() != observed.date()
            or membership.date() != end.date() or checked.date() != end.date()
            or max(end, membership, checked) > observed):
        raise ValueError("Inconsistent session or late scanner evidence.")
    if roster:
        stamp = parse_timestamp(roster["as_of"])
        if stamp.date() != end.date() or stamp > observed:
            roster = None
    roster = roster or {}
    reference = previous_session(scan, observed)
    stocks = {}
    measured = {"qualified", "outside_rule", "warming_up", "missing_previous_session"}
    excluded = set(actions["symbols"])
    for symbol, (token, rows) in batches.items():
        if (symbol in excluded or symbol not in receipts or type(token) is not int or token <= 0
                or scan["coverage"].get(symbol) not in measured):
            continue
        receipt = parse_timestamp(receipts[symbol])
        if not max(end, membership) <= receipt <= observed or not _complete(rows, end):
            continue
        prior = _prior(symbol, token, reference, priors.get(symbol), receipt)
        stocks[symbol] = dict(rows=rows, prior=prior, receipt=receipts[symbol],
                              sector=roster.get("sectors", {}).get(symbol))
    _sectors(scan["relative_moves"], stocks, roster, end)
    if actions["status"] != "checked" or observed >= end + INTERVAL:
        stocks = {}
    windows = {name: opening_moves._window(name, scan, stocks, roster) for name in ("gap", "since_open")}
    finish = datetime.combine(end.date(), time(9, 30), IST)
    if end < finish:
        first_15 = opening_moves._empty("waiting", "The first 15 minutes end at 09:30 IST. Waiting for that scan.")
    elif (not first_15 or not first_15.get("as_of") or parse_timestamp(first_15["end"]) != finish
          or not finish <= parse_timestamp(first_15["as_of"]) <= observed):
        first_15 = opening_moves._window("first_15", scan, stocks, roster)
    windows["first_15"] = first_15
    return dict(rule_version=opening_moves.RULE, source=CASH_FEED, windows=windows)
