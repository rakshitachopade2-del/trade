"""Peer-relative price screens from the inputs of a single completed live scan."""

from datetime import time
from decimal import Decimal
import sqlite3

from .kite_capture_data import CASH_FEED, INTERVAL, SOURCE
from .loader import IST, parse_timestamp
from .relative_moves import MIN_PEERS, RETURN_BARS, RULE_VERSION, THRESHOLD_PP, close_return_pct, qualify_relative


PEER_NAME = "Other eligible stocks in this Kite scan, equally weighted"
INDEX_NAME = "NSE:NIFTY 50"


def reference_window(rows, cutoff):
    """Seven consecutive same-session five-minute closes span exactly 30 minutes."""
    window = rows[-(RETURN_BARS + 1):]
    if len(window) != RETURN_BARS + 1:
        return None
    for i, row in enumerate(window):
        start, end = parse_timestamp(row[0]), parse_timestamp(row[1])
        if (start.date() != cutoff.date() or start.time() < time(9, 15)
                or end - start != INTERVAL or end != cutoff - INTERVAL * (RETURN_BARS - i)):
            return None
    return window


def unknown_market():
    return {"status": "unknown", "name": INDEX_NAME, "return_pct": None}


def observed_market(rows, token, cutoff, received):
    window = reference_window(rows, cutoff)
    if not window or received < cutoff or received.date() != cutoff.date():
        return unknown_market()
    first, last = window[0], window[-1]
    return {"status": "observed", "name": INDEX_NAME, "return_pct": float(close_return_pct(first[5], last[5])),
            "period_start": first[1], "bar_end": last[1], "first_close": first[5], "last_close": last[5],
            "available_at": received.astimezone(IST).isoformat(), "source": SOURCE.format(instrument_token=token)}


def index_outliers(returns, market):
    if market["status"] != "observed":
        return []
    benchmark = close_return_pct(market["first_close"], market["last_close"])
    changes = [(symbol, Decimal(str(change)) - benchmark) for symbol, change in returns.items()]
    changes.sort(key=lambda item: (-abs(item[1]), item[0]))
    return [{"symbol": symbol, "stock_return_pct": float(returns[symbol]), "benchmark_return_pct": float(benchmark),
             "excess_pp": float(gap), "quarterly_event": None}
            for symbol, gap in changes[:5] if abs(gap) >= THRESHOLD_PP]


def add_filing_context(outliers, observed, load_brief):
    """Attach an already-observed quarterly notice without attributing the price move to it."""
    if not outliers:
        return
    try:
        brief = load_brief(now=observed)
        if brief["status"] not in {"ready", "partial"} or brief["window_start"] != observed.date().isoformat():
            return
        by_symbol = {}
        for event in brief["events"]:
            if parse_timestamp(event["available_at"]) <= observed:
                by_symbol.setdefault(event["symbol"], {key: event[key] for key in
                    ("status", "event_date", "source", "source_url", "available_at")})
        for row in outliers:
            row["quarterly_event"] = by_symbol.get(row["symbol"])
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        # A missing or unreadable independent filing source leaves attribution unknown.
        return


def relative_snapshot(candidates, coverage, batches, cutoff, observed, market):
    returns = {}
    for symbol, (_, rows) in batches.items():
        if coverage.get(symbol) not in {"qualified", "outside_rule", "warming_up"}:
            continue
        window = reference_window(rows, cutoff)
        if window:
            returns[symbol] = close_return_pct(window[0][5], window[-1][5])
    if market is None or (market.get("status") == "observed" and
            (parse_timestamp(market["available_at"]) > observed or parse_timestamp(market["bar_end"]) != cutoff)):
        market = unknown_market()
    relative = qualify_relative(candidates, returns)
    rows = []
    for c in relative[:5]:
        stock = c["stock_return_pct"]
        rows.append({"symbol": c["symbol"], "direction": c["direction"], "level": c["level"],
                     "stock_return_pct": stock, "benchmark_return_pct": c["peer_return_pct"],
                     "excess_pp": c["relative_move_pp"], "peer_count": c["peer_count"],
                     "nifty_excess_pp": stock - market["return_pct"] if market["status"] == "observed" else None})
    return {"rule_version": RULE_VERSION, "benchmark_name": PEER_NAME, "peer_universe_size": len(returns),
            "qualified": len(relative), "ranked": rows, "market": market, "source": CASH_FEED,
            "peer_symbols": sorted(returns), "catalyst_status": "unknown", "market_outliers": index_outliers(returns, market)}


def relative_view(scan):
    detail = scan.get("relative_moves")
    if detail is None:
        # A persisted scan produced by an earlier rule version supplies no evidence for this experiment.
        message = ("Waiting for a capture from the relative-move scanner." if scan["as_of"]
                   else "Waiting for the first full-universe Kite capture.")
        return {"state": "waiting", "bar_end": None, "as_of": None, "rule_version": RULE_VERSION,
                "benchmark_name": PEER_NAME, "peer_universe_size": 0, "qualified": 0, "ranked": [],
                "market": unknown_market(), "market_outliers": [], "message": message, "source": CASH_FEED, "catalyst_status": "unknown"}
    message = scan["message"]
    if detail["peer_universe_size"] < MIN_PEERS + 1:
        message += " The comparison needs a stock and at least three peers with complete 30-minute returns."
    return {"market_outliers": [], **detail, "as_of": scan["as_of"], "bar_end": scan["bar_end"], "state": scan["state"], "message": message}
