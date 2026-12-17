"""Join a saved cash-price observation to public disclosures available at its decision time."""

from contextlib import closing
from datetime import timedelta
import json
import sqlite3

from . import catalyst_sources
from .exchange_brief import database
from .kite_capture_data import INTERVAL
from .loader import parse_timestamp
from .move_catalyst import LOOKBACK_HOURS, assess_catalyst
from .relative_moves import RETURN_BARS, close_return_pct


def timed_quarterly_notices(path, symbols, since, through, public_stop, *, include_status=False):
    """The brief also verifies quarterly periods in attached filings. Date-only notices lack intraday timing."""
    found = {}
    if not path.is_file():
        return found
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='notices'").fetchone():
            return found
        for key, raw in db.execute("""SELECT key,data FROM notices
                WHERE json_extract(data,'$.confirmed')=1 AND json_extract(data,'$.published_at') IS NOT NULL
                AND julianday(json_extract(data,'$.published_at')) >= julianday(?)""", (since.isoformat(),)):
            row = json.loads(raw)
            symbol = row["symbol"]
            if symbol not in symbols:
                continue
            seen, published = parse_timestamp(row["available_at"]), parse_timestamp(row["published_at"])
            if not (since <= published <= min(seen, public_stop) and seen <= through):
                continue
            found.setdefault(symbol, []).append({
                **({"notice_status": row.get("status"), "notice_period": row.get("period")} if include_status else {}),
                "id": key, "content_hash": key, "symbol": symbol, "title": row["title"],
                "summary": row["title"], "source": row["source"], "source_label": row["source"],
                "scope": "company", "source_kind": "company_filing",
                "url": row["source_url"], "published_at": row["published_at"], "first_seen_at": row["available_at"],
            })
    return found


def chart_return(row, start, observed):
    bars = row.get("bars", [])[-(RETURN_BARS + 1):]
    if len(bars) != RETURN_BARS + 1:
        return None
    for i, bar in enumerate(bars):
        close = parse_timestamp(bar["bar_end"])
        if close != start + i * INTERVAL or not close <= parse_timestamp(bar["available_at"]) <= observed:
            return None
    return close_return_pct(bars[0]["close"], bars[-1]["close"])


def observed_moves(scan, start, end, observed):
    relative = scan.get("relative_moves") or {}
    market = relative.get("market") or {}
    benchmark = None
    if (market.get("status") == "observed" and parse_timestamp(market["period_start"]) == start
            and parse_timestamp(market["bar_end"]) == end and end <= parse_timestamp(market["available_at"]) <= observed):
        benchmark = close_return_pct(market["first_close"], market["last_close"])
    returns, gaps = {}, {}
    for group, difference in (("ranked", "nifty_excess_pp"), ("market_outliers", "excess_pp"),
                              ("sector_outliers", "excess_pp")):
        for row in relative.get(group, []):
            symbol = row["symbol"]
            if row.get("stock_return_pct") is not None:
                returns[symbol] = row["stock_return_pct"]
            if benchmark is not None:
                gaps[symbol] = row.get(difference)
    for row in scan.get("ranked", []):
        symbol = row["symbol"]
        change = chart_return(row, start, observed)
        if change is not None:
            returns[symbol] = float(change)
            if benchmark is not None:
                gaps[symbol] = float(change - benchmark)
    return returns, gaps


def review_scan(scan, *, review_at=None, path=None, require_cache=False):
    """Preserve the price ranks and original evidence cutoff, including on an offline reassessment."""
    relative = scan.get("relative_moves") or {}
    groups = [scan.get("ranked", []), relative.get("ranked", []), relative.get("market_outliers", []),
              relative.get("sector_outliers", [])]
    symbols = {row["symbol"] for rows in groups for row in rows}
    if not symbols:
        return scan
    path = path or database()
    observed = parse_timestamp((scan.get("replay_origin") or {}).get("source_as_of", scan["as_of"]))
    end = parse_timestamp(scan["bar_end"])
    start = end - RETURN_BARS * INTERVAL
    if start.date() != end.date() or observed < end:
        raise ValueError("Invalid intraday catalyst observation")
    through = max(observed, review_at) if review_at else observed
    public_stop = min(through, end + timedelta(days=1))
    since = start - timedelta(hours=LOOKBACK_HOURS)
    try:
        items, coverage = catalyst_sources.read_evidence(symbols, as_of=observed, since=since, path=path)
        later_items, review_coverage = {}, None
        if through > observed:
            later_items, review_coverage = catalyst_sources.read_evidence(symbols, as_of=through, since=since, path=path,
                                                                         published_through=public_stop)
        notices = timed_quarterly_notices(path, symbols, since, through, public_stop)
    except (sqlite3.Error, OSError):
        if require_cache:
            raise
        # A source cache failure must leave the independently captured price screens usable.
        items, later_items, notices, coverage, review_coverage = {}, {}, {}, [], []
    returns, gaps = observed_moves(scan, start, end, observed)
    by_symbol = {}
    for symbol in symbols:
        assessment = assess_catalyst(symbol, start, end, observed, gaps.get(symbol),
                                     [*items.get(symbol, []), *notices.get(symbol, [])], coverage,
                                     review_as_of=through if through > observed else None, review_coverage=review_coverage,
                                     review_evidence=[*later_items.get(symbol, []), *notices.get(symbol, [])])
        by_symbol[symbol] = dict(assessment, stock_return_pct=returns.get(symbol))

    def attach(rows):
        return [dict(row, catalyst=by_symbol[row["symbol"]]) for row in rows]

    result = dict(scan, ranked=attach(groups[0]))
    if relative:
        result["relative_moves"] = dict(relative, ranked=attach(groups[1]), market_outliers=attach(groups[2]),
                                         catalyst_status="reviewed")
        if "sector_outliers" in relative:
            result["relative_moves"]["sector_outliers"] = attach(groups[3])
    return result


def persist_decisions(db, scan):
    relative = scan.get("relative_moves") or {}
    rows = [*scan.get("ranked", []), *relative.get("ranked", []), *relative.get("market_outliers", [])]
    records = {r["symbol"]: r["catalyst"] for r in rows}
    db.execute("""CREATE TABLE IF NOT EXISTS move_catalyst_decisions (
            scan_as_of TEXT NOT NULL, bar_end TEXT NOT NULL, symbol TEXT NOT NULL, rule_version TEXT NOT NULL,
            data TEXT NOT NULL, PRIMARY KEY (scan_as_of, symbol, rule_version)) WITHOUT ROWID""")
    db.executemany("INSERT OR IGNORE INTO move_catalyst_decisions VALUES (?,?,?,?,?)",
                   [(scan["as_of"], scan["bar_end"], s, r["rule_version"], json.dumps(dict(r, later_review=None), allow_nan=False))
                    for s, r in records.items()])
    db.execute("""CREATE TABLE IF NOT EXISTS move_catalyst_reviews (
            scan_as_of TEXT NOT NULL, symbol TEXT NOT NULL, rule_version TEXT NOT NULL, review_at TEXT NOT NULL,
            data TEXT NOT NULL, PRIMARY KEY (scan_as_of, symbol, rule_version, review_at)) WITHOUT ROWID""")
    for symbol, original in records.items():
        later = original.get("later_review")
        if later and (later["evidence"] or later["review_flag"] or later["status"] != original["status"]
                      or later.get("news_context") != original.get("news_context")):
            db.execute("INSERT OR IGNORE INTO move_catalyst_reviews VALUES (?,?,?,?,?)",
                       (scan["as_of"], symbol, original["rule_version"], later["as_of"], json.dumps(later, allow_nan=False)))
