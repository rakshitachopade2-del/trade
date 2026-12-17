"""Descriptive opening comparisons from completed, versioned cash-stock captures."""

from collections import defaultdict
from contextlib import closing
import csv
from datetime import datetime, time
import json
import math
from pathlib import Path
import sqlite3

from . import live_scanner as live, sector_data
from .kite_capture_data import CASH_FEED, ELIGIBILITY_SOURCE, INTERVAL, continuous_close
from .live_session_recheck import verified_rows
from .loader import IST, parse_timestamp
from .relative_moves import THRESHOLD_PP, close_return_pct, compare_peers
from .stock_review import previous_session, prior_bars

RULE = "opening-sector-moves-v1"
WINDOWS = ("gap", "since_open", "first_15")
READ_ERRORS = (OSError, sqlite3.Error, csv.Error, KeyError, TypeError, ValueError, OverflowError)


def _observed(scan):
    return parse_timestamp((scan.get("replay_origin") or {}).get("source_as_of", scan["as_of"]))


def inputs(db, scan, sectors, *, include_prior=True):
    """Reconstruct one eligible universe in an existing read transaction (sqlite3.Row).

    The review and the paper study share the same original per-stock receipt cutoffs.
    Missing prior-session evidence withholds the gap alone.
    """
    end, published = parse_timestamp(scan["bar_end"]), parse_timestamp(scan["as_of"])
    observed, active = _observed(scan), parse_timestamp(scan["universe_observed_at"])
    day = end.date()
    close = continuous_close(day, cas_eligible=True)
    actions = scan["corporate_actions"]
    checked = parse_timestamp(actions["observed_at"])
    if (scan["source"] != CASH_FEED or scan["rule_version"] != live.RULE
            or scan["session_date"] != day.isoformat() or not close or not time(9, 20) <= end.time() <= close
            or end.minute % 5 or end.second or end.microsecond or not end <= observed <= published < end + INTERVAL
            or active.date() != day or active > observed or checked.date() != day or checked > observed
            or actions["status"] != "checked" or not isinstance(actions["symbols"], list)):
        return {}
    row = db.execute("""SELECT u.members_json, s.prices, s.receipts FROM workspace_scans s
        JOIN universe_snapshots u ON u.observed_at = json_extract(s.payload, '$.universe_observed_at')
        WHERE s.as_of=? AND s.bar_end=? AND u.observed_at=? AND u.session_date=? AND u.source=?""",
        (scan["as_of"], scan["bar_end"], scan["universe_observed_at"], day.isoformat(), ELIGIBILITY_SOURCE)).fetchone()
    if not row:
        return {}
    tokens, prices, receipts = map(json.loads, row)
    if not isinstance(tokens, dict) or set(tokens) != set(scan["coverage"]):
        return {}
    reference = previous_session(scan, observed) if include_prior else None
    excluded = set(actions["symbols"])
    result = {}
    for symbol, token in tokens.items():
        if (symbol in excluded or symbol not in receipts or symbol not in prices
                or type(token) is not int or not 0 < token <= 2**63 - 1
                or scan["coverage"][symbol] not in {"qualified", "outside_rule", "warming_up", "missing_previous_session"}):
            continue
        receipt = parse_timestamp(receipts[symbol])
        if not max(active, end) <= receipt <= observed:
            continue
        rows, _ = verified_rows(db, symbol, token, day, end, receipt)
        if not rows or rows[-1][5] != prices[symbol]:
            continue
        prior, prior_at = prior_bars(db, symbol, token, reference, receipt) if reference else ([], None)
        result[symbol] = dict(token=token, rows=rows, prior=prior, prior_at=prior_at,
                              sector=sectors.get(symbol), receipt=receipts[symbol])
    return result


def _prices(stocks, window):
    prices = {}
    for symbol, stock in stocks.items():
        rows, prior = stock["rows"], stock["prior"]
        if window == "first_15" and len(rows) < 3:
            continue
        prices[symbol] = dict(opening=rows[0][2], last=rows[2 if window == "first_15" else -1][5],
                              prior_end=prior[-1][1] if prior else None, prior_close=prior[-1][5] if prior else None,
                              sector=stock["sector"], receipt=stock["receipt"])
    return prices


def comparisons(stocks, window="since_open"):
    """Compute decimal metrics from verified inputs before either top-five cut."""
    return _metrics(_prices(stocks, window), window)


def _metrics(prices, window, *, preview=False):
    if window not in WINDOWS or (window == "first_15" and preview):
        raise ValueError("Unknown opening comparison.")
    metrics, groups = {}, defaultdict(dict)
    for symbol, stock in prices.items():
        receipt = parse_timestamp(stock["receipt"])
        start = datetime.combine(receipt.date(), time(9, 15), IST).isoformat()
        if window == "gap":
            start = stock.get("prior_end")
            first, last = stock.get("prior_close"), stock["opening"]
            if not preview and start is None:
                continue
        else:
            first, last = stock["opening"], stock["last"]
        if not all(type(p) in (int, float) and math.isfinite(p) and p > 0 for p in (first, last)):
            continue
        change = close_return_pct(first, last)
        sector = stock["sector"]
        metrics[symbol] = dict(symbol=symbol, start=start, start_price=first, end_price=last,
                               available_at=stock["receipt"], stock_return_pct=change, sector=sector,
                               sector_return_pct=None, sector_excess_pp=None, sector_peer_count=0)
        if sector:
            # During the initial auction regime stocks could have distinct continuous closes.
            groups[sector, start][symbol] = change
    for values in groups.values():
        for symbol in values:
            _, average, gap, peers = compare_peers(values, symbol)
            metrics[symbol].update(sector_return_pct=average, sector_excess_pp=gap, sector_peer_count=len(peers))
    return metrics


def _empty(status, message):
    return dict(status=status, message=message, as_of=None, start=None, end=None, total=0, compared=0,
                over_1pp=0, sector_top=[], stock_top=[], sector_as_of=None,
                sector_source=sector_data.SOURCE_URL, sector_sha256=None)


def _top(rows, key):
    ranked = sorted(rows, key=lambda row: (-abs(row[key]), row["symbol"]))
    numbers = ("stock_return_pct", "sector_return_pct", "sector_excess_pp")
    return [{**row, **{k: float(row[k]) for k in numbers if row[k] is not None}} for row in ranked[:5]]


def summary(name, stocks, *, as_of, end, roster, universe_as_of, actions_as_of, preview=False):
    """Format comparable price pairs. A quote preview supplies no completed candles."""
    observed = parse_timestamp(as_of)
    roster = roster or {}
    end = parse_timestamp(end.isoformat())
    opening = datetime.combine(end.date(), time(9, 15), IST)
    finish = end
    if name == "first_15":
        finish = opening + 3 * INTERVAL
    elif name == "gap" and not preview:
        finish = opening
    if not opening <= finish <= end <= observed or end.date() != observed.date():
        raise ValueError("Invalid observation time for the requested opening window.")
    if preview:
        if end != observed:
            raise ValueError("The opening quote cutoff must equal its receipt time.")
        stocks = {symbol: dict(s, sector=s.get("sector", roster.get("sectors", {}).get(symbol)))
                  for symbol, s in stocks.items() if parse_timestamp(s["receipt"]) == observed}
    rows = list(_metrics(stocks, name, preview=preview).values())
    compared = [r for r in rows if r["sector_excess_pp"] is not None]
    starts = {r["start"] for r in rows}
    notes = []
    if not rows:
        if actions_as_of is None:
            notes.append("The ex-date check was unavailable for this capture.")
        elif name == "gap" and stocks:
            notes.append("No verified prior close was available.")
        else:
            notes.append("No eligible stocks with verified prices for this window.")
    elif not compared:
        notes.append("Sector comparisons unavailable. Stock moves are still shown.")
    elif len(compared) < len(rows):
        notes.append("Some stocks lack a verified sector or three comparable peers.")
    if name == "first_15" and end > finish:
        notes.append("The scanner captured the first 15 minutes later. Only the first three candles are measured.")
    return dict(status="available" if rows else "unavailable", message=" ".join(notes),
                as_of=as_of, start=next(iter(starts)) if len(starts) == 1 else None,
                end=as_of if preview else finish.isoformat(), total=len(rows), compared=len(compared),
                over_1pp=sum(abs(r["sector_excess_pp"]) >= THRESHOLD_PP for r in compared),
                sector_top=_top(compared, "sector_excess_pp"), stock_top=_top(rows, "stock_return_pct"),
                sector_as_of=roster.get("as_of"), sector_source=sector_data.SOURCE_URL,
                sector_sha256=roster.get("source_sha256"), universe_source=ELIGIBILITY_SOURCE,
                universe_as_of=universe_as_of, actions_as_of=actions_as_of)


def _window(name, scan, stocks, roster):
    actions = scan["corporate_actions"]
    window = summary(name, _prices(stocks, name), as_of=scan["as_of"], end=parse_timestamp(scan["bar_end"]),
                     roster=roster, universe_as_of=scan["universe_observed_at"],
                     actions_as_of=actions["observed_at"] if actions["status"] == "checked" else None)
    return dict(window, evidence_at=_observed(scan).isoformat())


def _load(db, path, scan, *, include_prior):
    try:
        roster = sector_data.roster_at(path, _observed(scan)) or {}
    except READ_ERRORS:
        # The independent sector cache cannot suppress verified stock movements.
        roster = {}
    return inputs(db, scan, roster.get("sectors", {}), include_prior=include_prior), roster


def _first_15(db, path, scan, stocks, roster):
    """Freeze at the first capture covering 09:30, including the roster known then."""
    end = parse_timestamp(scan["bar_end"])
    opening_end = datetime.combine(end.date(), time(9, 30), IST)
    if end < opening_end:
        return _empty("waiting", "The first 15 minutes end at 09:30 IST. Waiting for that scan.")
    first = db.execute("""SELECT as_of, bar_end, payload FROM workspace_scans
        WHERE as_of BETWEEN ? AND ? AND bar_end>=? AND json_extract(payload,'$.rule_version')=?
        ORDER BY as_of LIMIT 1""",
        (live.timestamp(opening_end), scan["as_of"], live.timestamp(opening_end), live.RULE)).fetchone()
    if not first:
        return _empty("unavailable", "No verified opening capture was saved.")
    if first["as_of"] != scan["as_of"]:
        scan = json.loads(first["payload"])
        if scan["as_of"] != first["as_of"] or scan["bar_end"] != first["bar_end"]:
            raise ValueError("Mismatched opening capture.")
        stocks, roster = _load(db, path, scan, include_prior=False)
    return _window("first_15", scan, stocks, roster)


def build(path, scan):
    """Attach independent descriptive windows without changing the rolling research protocol."""
    windows = {name: _empty("waiting", "Waiting for the first completed five-minute scan.") for name in WINDOWS}
    result = dict(rule_version=RULE, source=CASH_FEED, windows=windows)
    if not scan.get("as_of"):
        return result
    path = Path(path)
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN")
            stocks, roster = _load(db, path, scan, include_prior=True)
            for name in ("gap", "since_open"):
                windows[name] = _window(name, scan, stocks, roster)
            windows["first_15"] = _first_15(db, path, scan, stocks, roster)
    except READ_ERRORS:
        for name in WINDOWS:
            if windows[name]["status"] == "waiting":
                windows[name] = _empty("unavailable", "The saved opening inputs could not be verified.")
    return result
