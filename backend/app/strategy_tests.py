"""Versioned comparison of paper screens, sharing the original cash-only outcome engine."""

from collections import defaultdict
from contextlib import closing
from datetime import datetime
import hashlib
import json
import sqlite3
from statistics import mean

from fastapi import APIRouter, HTTPException

from . import live_scanner, opening_moves, paper_trial as trial, sector_data
from .kite_capture_data import CASH_FEED, ELIGIBILITY_SOURCE, SOURCE
from .loader import parse_timestamp
from .strategy_screens import METHODS, PERIODS, period_at, rank_screens

router = APIRouter()
VERSION = "session-screen-comparison-v1"
PROTOCOL = {
    "version": VERSION, "screens": METHODS, "rules": [live_scanner.RULE, opening_moves.RULE, trial.OUTCOME_RULE_VERSION],
    "periods": "Bar ends through 09:30, then through 10:00, then later, IST",
    "selection": "First appearance per stock, method, period and session in its top five. Symbol breaks ties.",
    "indicators": "Use verified prior continuous closes for warm-up. First approach compares to the open.",
    "input": "Original observed scan, ex-dates excluded, nonzero latest volume, original dated sector roster",
    "direction": "Long for support, lower band, low RSI, positive break or positive gap continuation. Reverse for fade.",
    **{k: trial.PROTOCOL[k] for k in ("entry", "exit", "costs_bps", "prospective", "data")},
}


def path_for(ledger_path):
    return ledger_path.with_suffix(".screens.sqlite3")


def screen_scan(cash, path, scan):
    """Reconstruct the exact inputs available when this scan was first published."""
    observed = parse_timestamp((scan.get("replay_origin") or {}).get("source_as_of", scan["as_of"]))
    published, end = parse_timestamp(scan["as_of"]), parse_timestamp(scan["bar_end"])
    origin = scan.get("replay_origin")
    if (scan["state"] not in {"current", "partial"}
            or (origin and parse_timestamp(origin["schedule_observed_at"]) > published)):
        return [], 0
    try:
        roster = sector_data.roster_at(path, observed) or {}
    except opening_moves.READ_ERRORS:
        roster = {}
    stocks = opening_moves.inputs(cash, scan, roster.get("sectors", {}))
    if not stocks:
        return [], 0
    period = period_at(end)
    actions = scan["corporate_actions"]
    records = []
    for pick in rank_screens(stocks):
        stock = stocks[pick["symbol"]]
        records.append(dict(
            **pick, session=scan["session_date"], period=period, family=period + "/" + pick["method"],
            signal_direction=pick["direction"], scan_as_of=scan["as_of"], bar_end=scan["bar_end"],
            instrument_token=stock["token"], price_source=SOURCE.format(instrument_token=stock["token"]),
            price_observed_at=stock["receipt"], prior_observed_at=stock["prior_at"],
            evidence_at=observed.isoformat(), universe_source=ELIGIBILITY_SOURCE,
            universe_observed_at=scan["universe_observed_at"], sector_source=sector_data.SOURCE_URL,
            sector_observed_at=roster.get("as_of"), sector_sha256=roster.get("source_sha256"),
            actions_source=actions["source"], actions_observed_at=actions["observed_at"],
            protocol_version=VERSION, input_rule=opening_moves.RULE, chart_rule=scan["rule_version"]))
    return records, len(stocks)


def evaluate_strategies(cash, cash_path, ledger_path, through, now, check_time):
    """Called inside the existing paper evaluation lock. No broker or model access."""
    check_time()
    upper = trial.stamp(through)
    with closing(trial.open_ledger(path_for(ledger_path))) as db:
        # Legacy tests may have just finished a long catch-up. Never backdate
        # registration to the earlier price cutoff.
        trial.register(db, now(), protocol=PROTOCOL)
        db.execute("""CREATE TABLE IF NOT EXISTS screen_scans (
            version TEXT NOT NULL, published_at TEXT NOT NULL, bar_end TEXT NOT NULL, measured INTEGER NOT NULL,
            picks TEXT NOT NULL, PRIMARY KEY(version,published_at))""")
        cursor = db.execute("SELECT max(published_at) FROM screen_scans WHERE version=?", (VERSION,)).fetchone()[0]
        # Release the cash read lock between scans, including during a long first backfill.
        scans = cash.execute("""SELECT as_of,bar_end FROM workspace_scans WHERE as_of>? AND as_of<=?
            AND json_extract(payload,'$.rule_version')=? ORDER BY as_of""",
                             (cursor or "", upper, live_scanner.RULE)).fetchall()
        for published, end in scans:
            check_time()
            with cash:
                cash.execute("BEGIN")
                scan = json.loads(cash.execute("SELECT payload FROM workspace_scans WHERE as_of=?", (published,)).fetchone()[0])
                try:
                    if scan["as_of"] != published or scan["bar_end"] != end:
                        raise ValueError("Inconsistent scan publication.")
                    records, measured = screen_scan(cash, cash_path, scan)
                except (KeyError, IndexError, TypeError, AttributeError, ArithmeticError) as exc:
                    raise ValueError(f"Unverifiable strategy input at {published}.") from exc
            check_time()
            # The ledger key makes repeated appearances and replays idempotent. Advance
            # only after the signal commit and its conservative frozen_at timestamp.
            trial.save_signals(db, records, now, version=VERSION)
            with db:
                latest = [{k: r[k] for k in ("symbol", "method", "rank", "direction", "reason", "scan_as_of", "bar_end")}
                          for r in records]
                db.execute("INSERT INTO screen_scans VALUES (?,?,?,?,?)",
                           (VERSION, published, end, measured, trial.encode(latest)))
        trial.score_saved(db, cash, through, version=VERSION, check_time=check_time)


def metric(method, rows):
    daily = defaultdict(list)
    for row in rows:
        if row["status"] == "scored":
            daily[row["session"]].append(row["gross"])
    returns = [x for moves in daily.values() for x in moves]
    by_day = [mean(xs) - 0.05 for xs in daily.values()]
    gross = mean(returns) if returns else None
    return dict(method=method, sessions=len(daily), scored=len(returns),
                pending=sum(r["status"] == "pending" for r in rows),
                missing=sum(r["status"] == "missing" for r in rows),
                ineligible=sum(r["status"] == "ineligible" for r in rows),
                positive=sum(x > 0 for x in returns), net_positive=sum(x > 0.05 for x in returns),
                mean_gross_pct=gross, mean_net_5bp_pct=gross - 0.05 if returns else None,
                mean_net_10bp_pct=gross - 0.1 if returns else None,
                opposite_net_5bp_pct=-gross - 0.05 if returns else None,
                daily_net_5bp_pct=mean(by_day) if by_day else None, worst_day_5bp_pct=min(by_day, default=None))


def summarize(rows):
    by_period = defaultdict(lambda: defaultdict(list))
    for row in rows:
        by_period[row["period"]][row["method"]].append(row)
    return [dict(period=p, sessions=len({r["session"] for group in by_period[p].values() for r in group}),
                 methods=[metric(m, by_period[p][m]) for m in METHODS]) for p in PERIODS]


def with_filters(buckets, pairs):
    """Compare confirmations on identical frozen level picks, never refilling skipped slots."""
    groups = defaultdict(list)
    for pick, gross in pairs:
        if pick["method"] != "levels" or gross is None:
            continue
        long = pick["direction"] == "long"
        rsi, bands, price = pick["rsi"], pick["bands"], pick["close"]
        oscillator = rsi is not None and (rsi <= 30 if long else rsi >= 70)
        band = bool(bands and bands["upper"] > bands["lower"] and
                    (price <= bands["lower"] if long else price >= bands["upper"]))
        groups[pick["period"]].append((pick["session"], gross, oscillator, band))
    results = []
    for bucket in buckets:
        values = groups[bucket["period"]]
        n = len(values)
        baseline = mean(g for _, g, _, _ in values) - 0.05 if n else None
        # A uniform selection of k out of a day's n level signals has expected
        # total k * that day's mean. Match the actual counts without resampling.
        daily = defaultdict(list)
        for session, gross, _, _ in values:
            daily[session].append(gross)
        expected = {day: mean(moves) - 0.05 for day, moves in daily.items()}
        checks = []
        for key in ("all", "rsi", "bands", "both"):
            trades = [(day, g) for day, g, r, b in values
                      if {"all": True, "rsi": r, "bands": b, "both": r and b}[key]]
            net = sum(g - 0.05 for _, g in trades) / n if n else None
            checks.append(dict(id=key, active=len(trades), scored=n, mean_net_5bp_pct=net,
                               mean_net_10bp_pct=sum(g - 0.10 for _, g in trades) / n if n else None,
                               same_day_random_5bp_pct=mean(expected[d] for d, _ in trades) if trades else None,
                               delta_5bp_pct=(net - baseline if key != "all" else 0.0) if n else None))
        results.append(dict(bucket, level_filters=checks, filter_rule="matched-level-confirmations-v1",
                            selection_rule="same-day-random-levels-v1"))
    return results


def report(path):
    started = through = last_scan = None
    rows = {"prospective": [], "retrospective": []}
    levels = defaultdict(list)
    latest = []
    if path.is_file():
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN")
            protocol = db.execute("SELECT * FROM protocols WHERE version=?", (VERSION,)).fetchone()
            if protocol:
                definition = trial.encode(PROTOCOL)
                if protocol["definition"] != definition or protocol["sha256"] != hashlib.sha256(definition.encode()).hexdigest():
                    raise ValueError("Inconsistent strategy protocol.")
                started, through = protocol["started_at"], protocol["as_of"]
                if through:
                    last = db.execute("""SELECT published_at,picks FROM screen_scans WHERE version=?
                        AND published_at<=? ORDER BY published_at DESC LIMIT 1""", (VERSION, through)).fetchone()
                    if last:
                        last_scan, latest = last[0], json.loads(last[1])
                    for row in db.execute("""SELECT session,scan_as_of,frozen_at,entry_at,
                        CASE WHEN family LIKE '%/levels' THEN signal END AS level_signal,
                        json_extract(signal,'$.method') AS method,json_extract(signal,'$.period') AS period,
                        coalesce(json_extract(outcome,'$.status'),'pending') AS status,
                        json_extract(outcome,'$.gross_pct') AS gross FROM paper_signals
                        WHERE version=? AND frozen_at IS NOT NULL AND scan_as_of<=?
                        ORDER BY session,scan_as_of,family,symbol""", (VERSION, through)):
                        forward = (parse_timestamp(started) <= parse_timestamp(row["scan_as_of"])
                                   <= parse_timestamp(row["frozen_at"]) < parse_timestamp(row["entry_at"]))
                        cohort = "prospective" if forward else "retrospective"
                        rows[cohort].append(row)
                        if row["level_signal"] and row["status"] == "scored":
                            levels[cohort].append((json.loads(row["level_signal"]), row["gross"]))
    return dict(protocol_version=VERSION, source=CASH_FEED, started_at=started, as_of=through,
                last_scan=last_scan, latest=latest, cohorts={k: with_filters(summarize(v), levels[k]) for k, v in rows.items()},
                methods=[dict(id=m, label=label, description=d) for m, (label, d) in METHODS.items()])


@router.get("/api/research/strategy-tests")
def strategy_tests():
    from . import screen_archive

    try:
        data = report(path_for(trial.LEDGER))
    except (OSError, sqlite3.Error, TypeError, KeyError, ValueError):
        raise HTTPException(503, detail="The local strategy comparison could not be verified.") from None
    try:
        archive = screen_archive.summary_for_desk()
        if archive:
            data["archive"] = archive
    except (OSError, KeyError, TypeError, ValueError, IndexError, OverflowError):
        data["archive_error"] = "The historical sample could not be verified. Live paper records are separate."
    return data
