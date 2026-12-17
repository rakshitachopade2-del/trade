"""Persist and serve actual full-universe chart scans from the local collector."""

import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException

from .chart_patterns import chart_priority, chart_setup
from .chart_context import live_chart_context
from .kite_capture_data import CASH_FEED, DATABASE, ELIGIBILITY_SOURCE, INTERVAL, SOURCE, continuous_close
from .loader import IST, parse_timestamp
from .live_relative import add_filing_context, relative_snapshot, relative_view
from .exchange_brief import read_brief
from .freshness import chart_freshness


RULE = "cash-level-review-live-v2"
router = APIRouter(prefix="/api/workspace")


def open_store(path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
    db = sqlite3.connect(path, timeout=15)
    db.execute("""CREATE TABLE IF NOT EXISTS universe_snapshots (
        observed_at TEXT PRIMARY KEY, session_date TEXT NOT NULL, source TEXT NOT NULL, members_json TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS workspace_scans (
        as_of TEXT PRIMARY KEY, bar_end TEXT NOT NULL, payload TEXT NOT NULL, ranked_all TEXT NOT NULL,
        prices TEXT NOT NULL, receipts TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS scan_candle_versions (
        symbol TEXT NOT NULL, token INTEGER NOT NULL, bar_start TEXT NOT NULL, bar_end TEXT NOT NULL,
        open REAL NOT NULL, high REAL NOT NULL, low REAL NOT NULL, close REAL NOT NULL, volume INTEGER NOT NULL,
        available_at TEXT NOT NULL, source TEXT NOT NULL, PRIMARY KEY(symbol,token,bar_start,available_at)
    ) WITHOUT ROWID""")
    db.execute("""CREATE TABLE IF NOT EXISTS context_session_links (
        session_date TEXT NOT NULL, prior TEXT NOT NULL, observed_at TEXT NOT NULL,
        PRIMARY KEY(session_date,prior,observed_at)) WITHOUT ROWID""")
    db.execute("""CREATE TABLE IF NOT EXISTS context_exdates (
        session_date TEXT NOT NULL, observed_at TEXT NOT NULL, symbols TEXT NOT NULL,
        PRIMARY KEY(session_date,observed_at)) WITHOUT ROWID""")
    return db


def timestamp(dt):
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("A timezone-aware observation time is required.")
    return dt.astimezone(IST).isoformat(timespec="microseconds")


def save_membership(path, session, observed, tokens):
    if observed.astimezone(IST).date() != session or not tokens:
        raise ValueError("A populated same-day NSE options universe is required.")
    fields = (timestamp(observed), session.isoformat(), ELIGIBILITY_SOURCE, json.dumps(tokens, sort_keys=True))
    with closing(open_store(path)) as db, db:
        db.execute("INSERT INTO universe_snapshots VALUES (?,?,?,?) ON CONFLICT DO NOTHING", fields)
        existing = db.execute("SELECT * FROM universe_snapshots WHERE observed_at=?", fields[:1]).fetchone()
        if existing != fields:
            raise ValueError("Conflicting universe snapshots have the same observation time.")


def read_row(path, table, sql, args=()):
    if not path.is_file():
        return None
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
            return None
        return db.execute(sql, args).fetchone()


def membership_at(db_path, as_of):
    row = read_row(db_path, "universe_snapshots", """SELECT observed_at,session_date,source,members_json
        FROM universe_snapshots WHERE observed_at <= ? ORDER BY observed_at DESC LIMIT 1""", (timestamp(as_of),))
    if row is None:
        return None
    return {"observed_at": row[0], "session_date": row[1], "source": row[2], "symbols": sorted(json.loads(row[3]))}


def empty_snapshot():
    return {"state": "waiting", "as_of": None, "bar_end": None, "session_date": None, "previous_session": None,
            "source": CASH_FEED, "rule_version": RULE, "universe_size": 0, "screened": 0, "qualified": 0,
            "coverage": {}, "ranked": [], "message": "Awaiting the first full-universe Kite capture."}


def chart_bars(rows, available_at):
    return [{"bar_end": r[1], "available_at": available_at, "open": r[2], "high": r[3],
             "low": r[4], "close": r[5]} for r in rows]


def assess_stock(symbol, token, current, prior, cutoff, received):
    """The normalized rows have already passed OHLC, order, timezone and session checks."""
    opening = cutoff.replace(hour=9, minute=15, second=0, microsecond=0)
    if not current or len(current) != (cutoff - opening) // INTERVAL:
        return "missing_current_bars", None, None
    last_close = current[-1][5]
    if prior is None:
        return "missing_previous_session", None, last_close
    if len(current) < 20:
        return "warming_up", None, last_close
    previous_date, high, low, basis_received = prior
    setup = chart_setup(high, low, [r[5] for r in current])
    if setup is None:
        return "outside_rule", None, last_close
    support = setup["direction"] == "support"
    direction = setup["direction"]
    gap = abs(last_close - setup["level"])
    reasons = [f"The last close approached the previous session's {direction} and finished ₹{gap:.2f} from it.",
               f"The gap is {100 * setup['distance_fraction']:.1f}% of the previous high–low range.",
               "Outer Bollinger Band reached." if setup["bb_confirmed"] else "Outer Bollinger Band was not reached.",
               f"14-period RSI is {setup['rsi']:.1f}."]
    bars = chart_bars(current, timestamp(received))
    return "qualified", {**setup, "symbol": symbol, "instrument_token": token, "source": SOURCE.format(instrument_token=token),
                         "close": last_close, "gap_rupees": gap, "approaching": True, "previous_high": high,
                         "previous_low": low, "previous_session": previous_date.isoformat(),
                         "previous_levels_observed_at": timestamp(basis_received),
                         "bar_end": timestamp(cutoff), "available_at": timestamp(received), "reasons": reasons,
                         "invalidation": ("A completed close below support or a widening gap ends this setup." if support
                                          else "A completed close above resistance or a widening gap ends this setup."),
                         "bars": bars}, last_close


def save_inputs(db, symbol, token, seen, rows):
    """Store the first observed version and subsequent OHLCV corrections; scan receipts are recorded separately."""
    if not rows:
        return
    existing = db.execute("""SELECT bar_start,bar_end,open,high,low,close,volume FROM scan_candle_versions
        WHERE symbol=? AND token=? AND bar_start BETWEEN ? AND ? AND available_at<=?
        ORDER BY bar_start,available_at""", (symbol, token, rows[0][0], rows[-1][0], seen))
    latest = {row[0]: row for row in existing}
    changed = [(symbol, token, *row, seen, SOURCE.format(instrument_token=token))
               for row in rows if row != latest.get(row[0])]
    db.executemany("INSERT INTO scan_candle_versions VALUES (?,?,?,?,?,?,?,?,?,?,?)", changed)


def assemble_snapshot(cutoff, received, previous, membership_seen, coverage, candidates, receipts, actions,
                      input_batches=None, previous_evidence=None, market_context=None, prior_levels=None,
                      replay_origin=None):
    """Use identical rules for a captured round and an on-demand review of its saved inputs."""
    if (membership_seen > received or parse_timestamp(actions["observed_at"]) > received
            or (previous_evidence and parse_timestamp(previous_evidence["available_at"]) > received)
            or received.date() != cutoff.date() or cutoff > received
            or any(parse_timestamp(t) > received for t in receipts.values())):
        raise ValueError("Scan cannot publish before all inputs are available.")
    candidates.sort(key=chart_priority)
    ranked = [{**item, "rank": i} for i, item in enumerate(candidates, start=1)]
    screened = sum(v in {"qualified", "outside_rule"} for v in coverage.values())
    issues = any(v not in {"qualified", "outside_rule", "warming_up", "known_ex_date"} for v in coverage.values())
    state = "partial" if issues or actions["status"] != "checked" else "current"
    message = "Five-minute scan complete."
    if issues:
        message = "Some stocks lack complete price or reference data. See the coverage counts."
    if any(v == "warming_up" for v in coverage.values()):
        message += " Ranking starts once 20 completed five-minute bars are available."
    if actions["status"] != "checked":
        message += " NSE ex-dates could not be checked. Rankings are provisional."
    snapshot = {"state": state, "as_of": timestamp(received), "bar_end": timestamp(cutoff),
                "session_date": cutoff.date().isoformat(), "previous_session": previous.isoformat() if previous else None,
                "source": CASH_FEED, "rule_version": RULE, "universe_observed_at": timestamp(membership_seen),
                "universe_size": len(coverage), "screened": screened, "qualified": len(ranked), "coverage": coverage,
                "ranked": ranked[:5], "message": message, "corporate_actions": actions,
                "previous_session_evidence": previous_evidence}
    if replay_origin is not None:
        if any(parse_timestamp(replay_origin[k]) > received for k in ("source_as_of", "schedule_observed_at")):
            raise ValueError("Reassessment evidence is later than publication.")
        snapshot["replay_origin"] = replay_origin
    snapshot["relative_moves"] = relative_snapshot(ranked, coverage, input_batches or {}, cutoff, received, market_context)
    outliers = snapshot["relative_moves"]["market_outliers"]
    for row in outliers:
        symbol = row["symbol"]
        prior = (prior_levels or {}).get(symbol)
        if not prior or prior[0] != previous or prior[3] > received:
            continue
        today = [r for r in input_batches[symbol][1] if parse_timestamp(r[0]).date() == cutoff.date()]
        direction = "resistance" if row["excess_pp"] > 0 else "support"
        row.update(direction=direction, level=prior[1] if direction == "resistance" else prior[2],
                   bars=chart_bars(today, receipts[symbol]), previous_session=previous.isoformat())
    input_as_of = parse_timestamp(replay_origin["source_as_of"]) if replay_origin else received
    add_filing_context(outliers, input_as_of, read_brief)
    return snapshot, ranked


def add_chart_context(db, snapshot, batches, cutoff, input_as_of):
    relative = snapshot["relative_moves"]
    displayed = snapshot["ranked"] + relative["ranked"] + relative["market_outliers"]
    shown = {c["symbol"] for c in displayed}
    context = live_chart_context(db, shown, batches or {}, snapshot["previous_session_evidence"], cutoff, input_as_of)
    for row in displayed:
        if row["symbol"] in context:
            row["timeframes"] = context[row["symbol"]]


def save_scan(path, cutoff, received, previous, membership_seen, coverage, candidates, prices, receipts, actions,
              input_batches=None, previous_evidence=None, market_context=None, prior_levels=None, reference_batches=None,
              replay_origin=None):
    from .workspace_alerts import process_scan

    if any(parse_timestamp(seen) > received for _, seen, _ in (reference_batches or {}).values()):
        raise ValueError("Scan cannot publish before all inputs are available.")
    snapshot, ranked = assemble_snapshot(cutoff, received, previous, membership_seen, coverage, candidates, receipts,
                                         actions, input_batches, previous_evidence, market_context, prior_levels,
                                         replay_origin)
    input_as_of = parse_timestamp(replay_origin["source_as_of"]) if replay_origin else received
    freshness = live_state(snapshot, received)["state"]
    with closing(open_store(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if replay_origin is not None:
            raw = db.execute("SELECT payload FROM workspace_scans WHERE as_of=? AND bar_end=?",
                             (replay_origin["source_as_of"], timestamp(cutoff))).fetchone()
            if not raw:
                raise ValueError("The original saved scan is missing.")
            raw = json.loads(raw[0])
            if raw.get("replay_origin") or raw["rule_version"] != replay_origin["source_rule"]:
                raise ValueError("A reassessment requires an original capture of the specified version.")
            existing = db.execute("""SELECT payload FROM workspace_scans WHERE bar_end=?
                AND json_extract(payload,'$.rule_version')=?
                AND json_extract(payload,'$.replay_origin.source_as_of')=? LIMIT 1""",
                (timestamp(cutoff), RULE, raw["as_of"])).fetchone()
            if existing:
                return json.loads(existing[0])
        newest = db.execute("SELECT bar_end FROM workspace_scans ORDER BY bar_end DESC LIMIT 1").fetchone()
        for symbol, (token, seen, rows) in (reference_batches or {}).items():
            save_inputs(db, symbol, token, seen, rows)
        # An offline interpretation reads existing candle versions. It cannot
        # create fresh price observations merely by publishing a revised scan.
        if replay_origin is None:
            for symbol, (token, rows) in (input_batches or {}).items():
                save_inputs(db, symbol, token, receipts[symbol], rows)
        if actions["status"] == "checked":
            db.execute("INSERT OR IGNORE INTO context_exdates VALUES (?,?,?)",
                       (cutoff.date().isoformat(), actions["observed_at"], json.dumps(actions["symbols"])))
        add_chart_context(db, snapshot, input_batches, cutoff, input_as_of)
        fields = (snapshot["as_of"], snapshot["bar_end"], json.dumps(snapshot, allow_nan=False),
                  json.dumps([{k: v for k, v in r.items() if k != "bars"} for r in ranked], allow_nan=False),
                  json.dumps(prices, allow_nan=False), json.dumps(receipts))
        db.execute("INSERT INTO workspace_scans VALUES (?,?,?,?,?,?)", fields)
        if freshness in {"current", "partial"} and (newest is None or fields[1] >= newest[0]):
            process_scan(db, snapshot, ranked if actions["status"] == "checked" else [], prices)
    return snapshot


def live_state(snapshot, now):
    cutoff = parse_timestamp(snapshot["bar_end"])
    if now.date() != cutoff.date() or now < cutoff or now >= cutoff + INTERVAL:
        return {**snapshot, "state": "stale", "message": "Last captured scan is stale. " + snapshot["message"]}
    return snapshot


def latest_scan(path, now):
    upper = now
    while True:
        row = read_row(path, "workspace_scans", """SELECT payload FROM workspace_scans
                      WHERE as_of <= ? AND bar_end <= ? ORDER BY bar_end DESC,
                      (json_extract(payload, '$.rule_version') = ?) DESC, as_of DESC LIMIT 1""",
                       (timestamp(now), timestamp(upper), RULE))
        if row is None:
            return empty_snapshot()
        snap = json.loads(row[0])
        cutoff = parse_timestamp(snap["bar_end"])
        close = continuous_close(cutoff.date(), cas_eligible=True)
        if close is not None and cutoff.time() <= close:
            break
        # Older collectors can write auction-time rows. Jump back to the
        # continuous close (or before a nonregular day) even on subsequent dates.
        upper = (datetime.combine(cutoff.date(), close, cutoff.tzinfo) if close else
                 cutoff.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(microseconds=1))
    if cutoff.date() == now.date() and cutoff.time() == close:
        return {**snap, "state": "closed", "message": "Continuous cash trading closed. " + snap["message"]}
    return live_state(snap, now)


@router.get("/charts")
def charts(as_of: str | None = None, later_review: bool = False, review_at: str | None = None):
    return _read_charts(as_of, later_review, review_at, include_sectors=False)


def _read_charts(as_of, later_review, review_at, *, include_sectors):
    """A pinned view uses only inputs known by as_of. Later news review is explicit on a pinned view."""
    from .workspace_catalysts import review_scan
    from .session_scanner import current

    now = datetime.now(IST)
    try:
        through = parse_timestamp(as_of) if as_of else now
        review = parse_timestamp(review_at) if review_at else now if later_review else through
        if through > now or review > now:
            raise ValueError("The requested time is in the future.")
        if review < through:
            raise ValueError("The news review must be at or after the requested price capture.")
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    try:
        display = current(DATABASE.with_suffix(".session.sock")) if as_of is None else None
        if display is not None:
            scan = display["scan"]
            if scan and parse_timestamp(scan["as_of"]) <= through:
                scan = live_state(scan, now)
            else:
                scan = dict(empty_snapshot(), session_only=True, message="Waiting for today's session-only scan.")
                if include_sectors and display.get("preview"):
                    from .opening_quotes import MAX_AGE
                    provisional = display["preview"]
                    at = parse_timestamp(provisional["windows"]["since_open"]["as_of"])
                    if at <= through <= at + MAX_AGE:
                        scan["opening"] = provisional
        else:
            scan = latest_scan(DATABASE, through)
            if as_of is None:
                from .reanalysis import load_reanalysis
                scan = load_reanalysis(DATABASE, scan, now)
            if include_sectors:
                from .sector_moves import with_sector_moves
                scan = with_sector_moves(DATABASE, scan)
        result = review_scan(scan, review_at=review)
        # Freshness describes the live view only. A pinned capture is a historical record.
        result["freshness"] = chart_freshness(result, now) if as_of is None else None
        return result
    except (sqlite3.Error, ValueError, OSError):
        raise HTTPException(503, detail="The local chart capture database is unavailable.") from None


@router.get("/relative-moves")
def relative_moves(as_of: str | None = None, later_review: bool = False, review_at: str | None = None):
    from . import opening_moves, opening_news, opening_quotes

    scan = _read_charts(as_of, later_review, review_at, include_sectors=True)
    now = datetime.now(IST)
    preview = None
    if as_of is None and not scan.get("session_only") and scan.get("session_date") != now.date().isoformat():
        preview = opening_quotes.read(DATABASE, now)
    # The first-15 capture can be earlier than the rolling scan. Keep its own evidence clock.
    review = parse_timestamp(review_at) if review_at else now if later_review or not as_of else parse_timestamp(as_of)
    opening = preview or opening_news.annotate(scan.get("opening") or opening_moves.build(DATABASE, scan), review_at=review)
    return {**relative_view(scan), "freshness": scan["freshness"], "opening": opening,
            "session_only": scan.get("session_only", False)}
