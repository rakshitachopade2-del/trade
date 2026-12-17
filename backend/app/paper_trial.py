"""Freeze paper research signals, then measure delayed 30-minute cash-stock outcomes locally."""

import argparse
import fcntl
import hashlib
import json
import logging
import os
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta
from threading import Event

from fastapi import APIRouter, HTTPException

from . import exchange_brief
from .kite_capture_data import DATABASE, continuous_close
from .loader import IST, parse_timestamp
from .paper_outcomes import OUTCOME_RULE_VERSION, entry_at, score_signal
from .paper_signals import CHART_RULE, NEWS_RULE, RELATIVE_RULE, SIGNAL_RULE, freeze_signals
from .session_cutoff import check_collection, collection_deadline, run_collection_cli
from .workspace_activity import worker_activity

VERSION = "live-cash-paper-v1"
LEDGER = DATABASE.parents[1] / "strategies" / "paper-tests.sqlite3"
METHODS = {"outlier": ("momentum", "fade", "news_fade"), "level": ("level", "opposite_level")}
PROTOCOL = {
    "version": VERSION,
    "rules": [SIGNAL_RULE, CHART_RULE, RELATIVE_RULE, NEWS_RULE, OUTCOME_RULE_VERSION],
    "observations": "First eligible displayed stock per session and family in publication order",
    "methods": METHODS,
    "entry": "First five-minute bar opening at least 60 seconds after actionable scan publication",
    "exit": "Last close of six consecutive same-session bars starting with entry",
    "costs_bps": [0, 5, 10],
    "controls": "Opposite side on the same stock and timestamps; staying flat returns zero",
    "news": "Original timestamped catalyst v3 annotation and coverage; later reviews excluded",
    "news_fade": "Fade the index-relative outlier with routine or no matching news and partial or complete coverage; otherwise stay flat at zero cost",
    "weight": "Equal weight per scored stock/session within family",
    "prospective": "Protocol registered by scan publication and signal durably saved before entry",
    "data": "Locally captured option-eligible NSE cash underlyings; first available eligible price version",
}
router = APIRouter()
LOG = logging.getLogger(__name__)


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def clock():
    return datetime.now(IST)


def stamp(value):
    return value.astimezone(IST).isoformat(timespec="microseconds")


def open_ledger(path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS protocols (
            version TEXT PRIMARY KEY, definition TEXT NOT NULL, sha256 TEXT NOT NULL,
            started_at TEXT NOT NULL, as_of TEXT);
        CREATE TABLE IF NOT EXISTS paper_signals (
            version TEXT NOT NULL, session TEXT NOT NULL, family TEXT NOT NULL, symbol TEXT NOT NULL,
            scan_as_of TEXT NOT NULL, entry_at TEXT NOT NULL, frozen_at TEXT, signal TEXT NOT NULL,
            outcome_as_of TEXT, outcome TEXT,
            PRIMARY KEY(version,session,family,symbol));
        CREATE TABLE IF NOT EXISTS scan_cursors (
            version TEXT NOT NULL, session TEXT NOT NULL, published_at TEXT NOT NULL,
            PRIMARY KEY(version,session));
    """)
    return db


def register(db, when, *, protocol=PROTOCOL):
    definition = encode(protocol)
    version = protocol["version"]
    digest = hashlib.sha256(definition.encode()).hexdigest()
    with db:
        db.execute("INSERT OR IGNORE INTO protocols VALUES (?,?,?,?,NULL)", (version, definition, digest, stamp(when)))
    row = db.execute("SELECT * FROM protocols WHERE version=?", (version,)).fetchone()
    if row["definition"] != definition or row["sha256"] != digest:
        raise ValueError("The stored paper protocol differs from this version.")
    return row


def save_signals(db, signals, now, *, version=VERSION):
    with db:
        db.executemany("""INSERT OR IGNORE INTO paper_signals
            (version,session,family,symbol,scan_as_of,entry_at,signal) VALUES (?,?,?,?,?,?,?)""",
                       [(version, s["session"], s["family"], s["symbol"], s["scan_as_of"],
                         stamp(entry_at(s["scan_as_of"])), encode(s)) for s in signals])
    # Read the clock after commit. On recovery this remains a conservative upper bound on first durable storage.
    confirmed = stamp(now())
    with db:
        db.execute("UPDATE paper_signals SET frozen_at=? WHERE version=? AND frozen_at IS NULL", (confirmed, version))


def score_saved(db, cash, through, *, check_time=None, version=VERSION):
    evaluated = stamp(through)
    with db:
        candidates = db.execute("""SELECT rowid, signal FROM paper_signals WHERE version=? AND frozen_at IS NOT NULL AND scan_as_of<=?
            AND (outcome_as_of IS NULL OR outcome_as_of < ?)
            AND (outcome IS NULL OR json_extract(outcome,'$.status') IN ('pending','missing'))
            ORDER BY session,scan_as_of,family,symbol""", (version, evaluated, evaluated)).fetchall()
        for row in candidates:
            if check_time:
                check_time()
            result = score_signal(cash, json.loads(row["signal"]), through)
            db.execute("""UPDATE paper_signals SET outcome_as_of=?,outcome=? WHERE rowid=?
                          AND (outcome_as_of IS NULL OR outcome_as_of < ?)
                          AND (outcome IS NULL OR json_extract(outcome,'$.status') IN ('pending','missing'))""",
                       (evaluated, encode(result), row["rowid"], evaluated))
        if check_time:
            check_time()
        db.execute("UPDATE protocols SET as_of=? WHERE version=? AND (as_of IS NULL OR as_of<?)",
                   (evaluated, version, evaluated))


def run_once(cash_path=DATABASE, news_path=None, ledger_path=LEDGER, *, now=clock, deadline=None):
    # The long-lived watch lock owns the schedule, not the evaluations between ticks.
    ledger_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with ledger_path.with_suffix(".evaluation.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return evaluate(cash_path, news_path, ledger_path, now, deadline)


def evaluate(cash_path, news_path, ledger_path, now, deadline):
    from .strategy_tests import evaluate_strategies

    def check_time():
        if deadline:
            check_collection(deadline, now())

    through = now()
    check_time()
    news_path = news_path or exchange_brief.database()
    with closing(open_ledger(ledger_path)) as ledger:
        register(ledger, through)
        if not cash_path.is_file():
            return
        with closing(sqlite3.connect(cash_path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)) as cash:
            cash.row_factory = sqlite3.Row
            if not cash.execute("SELECT 1 FROM sqlite_master WHERE name='workspace_scans'").fetchone():
                return
            # Catch up previous sessions after a restart. Missed captures retain their real, later freeze time.
            sessions = cash.execute("""SELECT substr(as_of,1,10),max(as_of) FROM workspace_scans
                                       WHERE as_of<=? GROUP BY 1 ORDER BY 1""", (stamp(through),)).fetchall()
            for day, newest in sessions:
                prior = ledger.execute("SELECT published_at FROM scan_cursors WHERE version=? AND session=?",
                                       (VERSION, day)).fetchone()
                if prior and prior[0] >= newest:
                    continue
                seen = {tuple(r) for r in ledger.execute("SELECT family,symbol FROM paper_signals WHERE version=? AND session=?",
                                                         (VERSION, day))}
                signals = freeze_signals(cash_path, news_path, datetime.fromisoformat(day).date(),
                                         parse_timestamp(newest), after=parse_timestamp(prior[0]) if prior else None, seen=seen)
                check_time()
                save_signals(ledger, signals, now)
                with ledger:
                    ledger.execute("""INSERT INTO scan_cursors VALUES (?,?,?)
                       ON CONFLICT(version,session) DO UPDATE SET published_at=max(published_at,excluded.published_at)""",
                                   (VERSION, day, newest))
            score_saved(ledger, cash, through, check_time=check_time)
            evaluate_strategies(cash, cash_path, ledger_path, through, now, check_time)


def metric(method, values, kind=None, coverage=None):
    n = len(values)
    trades = [x for x in values if x is not None]
    total = sum(trades)
    active = len(trades)
    return dict(method=method, news_kind=kind, news_coverage=coverage, scored=n, active=active,
                positive=sum(x > 0 for x in trades), net_positive=sum(x > 0.05 for x in trades),
                mean_gross_pct=total / n if n else None,
                mean_net_5bp_pct=(total - active * 0.05) / n if n else None,
                mean_net_10bp_pct=(total - active * 0.10) / n if n else None)


def summarize(rows):
    totals = dict(scored=0, pending=0, missing=0, ineligible=0)
    sessions = set()
    methods = defaultdict(list)
    groups = defaultdict(list)
    for row in rows:
        sessions.add(row["session"])
        totals[row["status"]] += 1
        if row["status"] != "scored":
            continue
        gross = row["gross_pct"]
        effects = [gross, -gross]
        if row["family"] == "outlier":
            take = row["news_kind"] in {"routine", "no_match"} and row["news_coverage"] in {"complete", "partial"}
            effects.append(-gross if take else None)
        for method, effect in zip(METHODS[row["family"]], effects, strict=True):
            methods[method].append(effect)
            groups[method, row["news_kind"], row["news_coverage"]].append(effect)
    return dict(first_session=min(sessions, default=None), last_session=max(sessions, default=None),
                sessions=len(sessions), signals=sum(totals.values()), **totals,
                methods=[metric(m, methods[m]) for names in METHODS.values() for m in names],
                by_news=[metric(m, values, k, c) for (m, k, c), values in sorted(groups.items())])


def report(path=LEDGER):
    started = through = None
    cohorts = {"prospective": [], "retrospective": []}
    if path.is_file():
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN")
            row = db.execute("SELECT started_at,as_of FROM protocols WHERE version=?", (VERSION,)).fetchone()
            if row:
                started, through = row
                rows = db.execute("""SELECT session, family, scan_as_of, frozen_at, entry_at,
                            json_extract(signal,'$.news_kind') AS news_kind,
                            json_extract(signal,'$.news_coverage') AS news_coverage,
                            coalesce(json_extract(outcome,'$.status'),'pending') AS status,
                            json_extract(outcome,'$.gross_pct') AS gross_pct
                        FROM paper_signals WHERE version=? AND scan_as_of<=? AND frozen_at IS NOT NULL
                        ORDER BY session,scan_as_of,family,symbol""", (VERSION, through))
                for r in rows:
                    forward = (parse_timestamp(started) <= parse_timestamp(r["scan_as_of"])
                               <= parse_timestamp(r["frozen_at"]) < parse_timestamp(r["entry_at"]))
                    cohorts["prospective" if forward else "retrospective"].append(r)
    return dict(protocol_version=VERSION, started_at=started, as_of=through,
                cohorts={k: summarize(v) for k, v in cohorts.items()})


@router.get("/api/research/paper-tests")
def paper_tests():
    from .freshness import paper_freshness

    try:
        result = report()
        return {**result, "freshness": paper_freshness(result, datetime.now(IST))}
    except (sqlite3.Error, OSError, KeyError, ValueError):
        raise HTTPException(503, detail="The local paper test ledger could not be read.") from None


def watch(stop):
    start = clock()
    day = start.date()
    close = continuous_close(day, cas_eligible=True)
    if close is None:
        return
    deadline = min(datetime.combine(day, close, IST) + timedelta(minutes=12), collection_deadline(start))
    if start >= deadline or stop.is_set():
        return
    LEDGER.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with LEDGER.with_suffix(".lock").open("a") as lock, worker_activity(LEDGER, "paper", clock) as phase:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        while not stop.is_set() and clock() < deadline:
            phase("running", "Checking saved signals and scoring available paper-test outcomes.")
            try:
                run_once()
            except BlockingIOError:
                state, message = "between", "An on-demand evaluation is already checking paper outcomes."
            except (OSError, sqlite3.Error, ValueError):
                LOG.exception("Could not update the local paper tests")
                state, message = "error", "The latest paper-test check failed."
            else:
                state, message = "between", "Paper-test check finished."
            finished = clock()
            if finished >= deadline:
                return
            wake = min(finished + timedelta(seconds=20), deadline)
            phase(state, message, wake if wake < deadline else None)
            if stop.wait((wake - finished).total_seconds()):
                return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true", help="Check saved scanner observations through the session close.")
    args = parser.parse_args()
    if args.watch:
        run_collection_cli(lambda: watch(Event()))
    else:
        run_once()
        print(json.dumps(report(), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
