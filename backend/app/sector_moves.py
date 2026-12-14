"""Compare the full eligible universe with same-sector peers at a saved price cutoff."""

from collections import defaultdict
from contextlib import closing
import csv
from datetime import date, datetime
import json
import sqlite3

from .chart_context import live_chart_context
from .exchange_brief import read_brief
from .kite_capture_data import continuous_close
from .live_relative import add_filing_context, reference_window
from .live_scanner import chart_bars
from .live_session_recheck import verified_rows
from .loader import IST, parse_timestamp
from .relative_moves import MIN_PEERS, THRESHOLD_PP, close_return_pct, compare_peers, validated_changes
from .sector_data import SOURCE_URL, roster_at

RULE = "broad-sector-30m-v1"


def sector_comparisons(returns, sectors, market):
    """Use the other measured cash stocks in the sector, excluding the stock itself."""
    groups = defaultdict(dict)
    for symbol, change in validated_changes(returns).items():
        if sectors.get(symbol):
            groups[sectors[symbol]][symbol] = change
    nifty = None
    if market["status"] == "observed":
        nifty = close_return_pct(market["first_close"], market["last_close"])
    metrics, ranked = {}, []
    for sector, changes in groups.items():
        for symbol in changes:
            stock, average, gap, peers = compare_peers(changes, symbol)
            metrics[symbol] = {
                "sector": sector, "sector_peer_count": len(peers),
                "sector_return_pct": float(average) if average is not None else None,
                "sector_excess_pp": float(gap) if gap is not None else None,
            }
            if gap is None or abs(gap) < THRESHOLD_PP:
                continue
            row = {
                "symbol": symbol, "stock_return_pct": float(stock), **metrics[symbol],
                "benchmark_return_pct": float(nifty) if nifty is not None else None,
                "excess_pp": float(stock - nifty) if nifty is not None else None,
                "quarterly_event": None, "sector_peers": peers,
            }
            ranked.append((abs(gap), row))
    ranked.sort(key=lambda item: (-item[0], item[1]["symbol"]))
    return metrics, [row for _, row in ranked[:5]]


def _inputs(db, scan, cutoff, observed):
    """Reconstruct each original response, ignoring any subsequent price corrections."""
    stamp = scan["universe_observed_at"]
    if parse_timestamp(stamp) > observed:
        raise ValueError("The eligible universe was unavailable.")
    record = db.execute("""SELECT members_json, receipts, prices FROM universe_snapshots, workspace_scans
        WHERE observed_at=? AND session_date=? AND as_of=? AND bar_end=?""",
        (stamp, scan["session_date"], scan["as_of"], scan["bar_end"])).fetchone()
    if not record:
        raise ValueError("The original price inputs are unavailable.")
    tokens, receipts, prices = map(json.loads, record)
    batches, changes = {}, {}
    for symbol in scan["relative_moves"]["peer_symbols"]:
        if symbol not in tokens or symbol not in receipts:
            continue
        seen = parse_timestamp(receipts[symbol])
        if not cutoff <= seen <= observed:
            continue
        token = tokens[symbol]
        rows, _ = verified_rows(db, symbol, token, cutoff.date(), cutoff, seen)
        window = reference_window(rows, cutoff)
        if window and window[-1][5] == prices.get(symbol):
            changes[symbol] = close_return_pct(window[0][5], window[-1][5])
            batches[symbol] = token, rows
    return changes, batches, receipts


def _attach_charts(db, outliers, scan, batches, receipts, cutoff, observed):
    if not outliers:
        return
    # The writer has recorded the session links. Passing no new evidence keeps this read-only.
    symbols = {r["symbol"] for r in outliers}
    frames = live_chart_context(db, symbols, batches, None, cutoff, observed)
    previous = date.fromisoformat(scan["previous_session"]) if scan.get("previous_session") else None
    close = continuous_close(previous, cas_eligible=None) if previous else None
    for row in outliers:
        symbol = row["symbol"]
        token, rows = batches[symbol]
        row["bars"] = chart_bars(rows, receipts[symbol])
        row["timeframes"] = frames.get(symbol, [])
        if close:
            prior, _ = verified_rows(db, symbol, token, previous, datetime.combine(previous, close, IST), observed)
            if prior:
                resistance = row["sector_excess_pp"] > 0
                row["direction"] = "resistance" if resistance else "support"
                row["level"] = max(bar[3] for bar in prior) if resistance else min(bar[4] for bar in prior)
                row["previous_session"] = previous.isoformat()
    add_filing_context(outliers, observed, read_brief)


def with_sector_moves(path, scan, *, classification_cutoff=None):
    """Read-only overlay, also available for rows written by a running older collector."""
    relative = scan.get("relative_moves")
    if not relative or "sector_coverage" in relative:
        return scan
    total = relative["peer_universe_size"]
    coverage = {
        "rule_version": RULE, "source_url": SOURCE_URL, "as_of": None, "source_sha256": None,
        "status": "unavailable", "compared": 0, "total": total,
        "message": "No Nifty 500 sector list was available at this scan.",
    }
    metrics, outliers = {}, []
    try:
        observed = parse_timestamp((scan.get("replay_origin") or {}).get("source_as_of", scan["as_of"]))
        cutoff = parse_timestamp(scan["bar_end"])
        # An explicit reanalysis may use today's newly acquired reference. The price
        # and original news clocks remain pinned, including on a manual reanalysis.
        as_of = classification_cutoff or observed
        roster = roster_at(path, as_of) if as_of.date() == observed.date() else None
        if not total:
            coverage["message"] = "Waiting for complete 30-minute stock moves."
        elif roster and cutoff.date() == observed.date():
            coverage.update(as_of=roster["as_of"], source_sha256=roster["source_sha256"])
            with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                db.row_factory = sqlite3.Row
                db.execute("BEGIN")
                changes, batches, receipts = _inputs(db, scan, cutoff, observed)
                metrics, outliers = sector_comparisons(changes, roster["sectors"], relative["market"])
                _attach_charts(db, outliers, scan, batches, receipts, cutoff, observed)
            count = sum(v["sector_excess_pp"] is not None for v in metrics.values())
            coverage["compared"] = count
            if count:
                coverage["status"] = "available" if count == total else "partial"
            coverage["message"] = (
                f"Broad Nifty 500 sectors. Each stock needs {MIN_PEERS} other priced peers in its sector."
            )
    except (OSError, sqlite3.Error, csv.Error, KeyError, TypeError, ValueError):
        # A sector reference or optional archive read must never hide the original Nifty screen.
        metrics, outliers = {}, []
        coverage["message"] = "The sector reference or saved price inputs could not be verified."
    missing = {"sector": None, "sector_peer_count": None, "sector_return_pct": None, "sector_excess_pp": None}
    market = [{**r, **metrics.get(r["symbol"], missing)} for r in relative.get("market_outliers", [])]
    return {**scan, "relative_moves": {**relative, "sector_outliers": outliers,
                                      "sector_coverage": coverage, "market_outliers": market}}
