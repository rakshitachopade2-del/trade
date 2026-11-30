"""Build and read the private, versioned strategy comparison on this computer."""

import argparse
import hashlib
import json
import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException

from .chart_context import CLOSE, OPEN, timeframe_context
from .chart_trial import INPUT_FILES, interval_bars, read_inputs
from .history import DIRECTORIES, PRIVATE_DATA, chart_bar
from .loader import IST, parse_timestamp

router = APIRouter(prefix="/api/strategies")
DATABASE = PRIVATE_DATA / "strategies" / "experiments.sqlite3"


def dump(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":"))


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS experiments (
        cohort TEXT NOT NULL, fingerprint TEXT NOT NULL, recorded_at TEXT NOT NULL,
        metadata TEXT NOT NULL, summary TEXT NOT NULL,
        PRIMARY KEY (cohort, fingerprint))""")
    db.execute("""CREATE TABLE IF NOT EXISTS scan_stops (
        cohort TEXT NOT NULL, fingerprint TEXT NOT NULL, as_of TEXT NOT NULL,
        blind TEXT NOT NULL, revealed TEXT NOT NULL, PRIMARY KEY (cohort, fingerprint, as_of),
        FOREIGN KEY (cohort, fingerprint) REFERENCES experiments(cohort, fingerprint))""")
    db.execute("""CREATE TABLE IF NOT EXISTS current_experiments (
        cohort TEXT PRIMARY KEY, fingerprint TEXT NOT NULL,
        FOREIGN KEY (cohort, fingerprint) REFERENCES experiments(cohort, fingerprint))""")
    db.execute("""CREATE TABLE IF NOT EXISTS experiment_navigation (
        cohort TEXT NOT NULL, fingerprint TEXT NOT NULL, stops TEXT NOT NULL,
        PRIMARY KEY (cohort, fingerprint),
        FOREIGN KEY (cohort, fingerprint) REFERENCES experiments(cohort, fingerprint))""")


def index_stops(db):
    """Build a compact blind index once per revision, including pre-index local runs."""
    unindexed = db.execute("""SELECT e.cohort,e.fingerprint FROM experiments e
        LEFT JOIN experiment_navigation n USING (cohort,fingerprint) WHERE n.fingerprint IS NULL""").fetchall()
    for cohort, fingerprint in unindexed:
        rows = db.execute("""SELECT as_of,json_array_length(blind,'$.ranked.levels'),
                             json_array_length(blind,'$.ranked.overreaction'),
                             json_array_length(blind,'$.outliers') FROM scan_stops
                             WHERE cohort=? AND fingerprint=? ORDER BY as_of""", (cohort, fingerprint))
        times = []
        signals = {"levels": [], "overreaction": []}
        outlier_times = []
        for as_of, n_levels, n_relative, n_outliers in rows:
            times.append(as_of)
            if n_levels:
                signals["levels"].append(as_of)
            if n_relative:
                signals["overreaction"].append(as_of)
            if n_outliers:
                outlier_times.append(as_of)
        navigation = {"as_of_times": times, "signal_times": signals, "outlier_times": outlier_times,
                      "scan_count": len(times)}
        db.execute("INSERT INTO experiment_navigation VALUES (?, ?, ?)", (cohort, fingerprint, dump(navigation)))


def save_report(db, report):
    cohort, fingerprint = report["cohort"], report["fingerprint"]
    recorded = datetime.now(IST).isoformat()
    # Metadata is visible before reveal. Keep the admissible fields explicit.
    metadata = {key: report[key] for key in (
        "cohort", "fingerprint", "evaluation_start", "evaluation_end", "sources",
        "availability", "archive_revision", "input_sha256", "rule_versions",
    )}
    for key in ("mode", "protocol", "strategies", "symbols", "price_basis_check", "excluded_sessions"):
        if key in report:
            metadata[key] = report[key]
    metadata["recorded_at"] = recorded
    db.execute("INSERT INTO experiments VALUES (?, ?, ?, ?, ?)",
               (cohort, fingerprint, recorded, dump(metadata),
                dump({"summary": report["summary"], "paired_summary": report["paired_summary"]})))

    # Even an empty shortlist has a scan stop and a (possibly null) outcome for each method.
    outcomes = {row["as_of"]: row for row in report["outcomes"]}
    if len(outcomes) != len(report["outcomes"]) or len(outcomes) != len(report["scans"]) or not outcomes:
        raise ValueError("The strategy report has missing or duplicate outcome records.")
    for scan in report["scans"]:
        as_of = scan["as_of"]
        outcome = outcomes.pop(as_of, None)
        if outcome is None:
            raise ValueError("The strategy report contains a scan without its matching outcome record.")
        blind = {key: scan[key] for key in ("as_of", "bar_end", "coverage", "ranked")}
        for key in ("charts", "peer_inputs", "outliers"):
            if key in scan:
                blind[key] = scan[key]
        db.execute("INSERT INTO scan_stops VALUES (?, ?, ?, ?, ?)",
                   (cohort, fingerprint, as_of, dump(blind), dump(outcome)))


def refresh_archives(root, path):
    """Atomically select the current version of both cohorts and retain all previous runs."""
    # The HTTP reader never imports or calls the evaluation engine.
    from .strategy_trial import build_strategy_trial, trial_fingerprint

    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        os.fchmod(fd, 0o600)
    finally:
        os.close(fd)
    result = {}
    with closing(sqlite3.connect(path, timeout=30)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        initialize(db)
        index_stops(db)
        db.commit()
        # A failed first build leaves an empty readable catalogue. A failed revision
        # leaves both previous cohort selections intact.
        db.execute("BEGIN IMMEDIATE")
        for cohort, name in DIRECTORIES.items():
            directory = root / name
            fingerprint = trial_fingerprint(directory, cohort)
            existing = db.execute("SELECT 1 FROM experiments WHERE cohort=? AND fingerprint=?",
                                  (cohort, fingerprint)).fetchone()
            if existing is None:
                report = build_strategy_trial(directory, cohort)
                if report["fingerprint"] != fingerprint or report["cohort"] != cohort:
                    raise ValueError("Strategy inputs changed during evaluation. Retry after the archive settles.")
                save_report(db, report)
            db.execute("""INSERT INTO current_experiments VALUES (?, ?) ON CONFLICT(cohort) DO UPDATE
                       SET fingerprint=excluded.fingerprint WHERE fingerprint <> excluded.fingerprint""",
                       (cohort, fingerprint))
            result[cohort] = {"fingerprint": fingerprint, "state": "reused" if existing else "built"}
        index_stops(db)
        for cohort, name in DIRECTORIES.items():
            if trial_fingerprint(root / name, cohort) != result[cohort]["fingerprint"]:
                raise ValueError("Strategy inputs changed before publication. Retry after the archive settles.")
    return result


@contextmanager
def reader():
    try:
        DATABASE.stat()
    except FileNotFoundError:
        yield None
        return
    except OSError:
        raise HTTPException(503, detail="The local strategy database is unavailable.") from None
    try:
        with closing(sqlite3.connect(DATABASE.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            # Keep the catalogue and its scan-stop reads on a consistent snapshot during a rebuild.
            db.execute("BEGIN")
            yield db
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError):
        raise HTTPException(503, detail="The saved strategy experiments could not be read.") from None


def select_experiment(db, cohort, run_id):
    if cohort not in DIRECTORIES:
        raise HTTPException(404, detail="Unknown strategy period.")
    row = None
    if db is not None:
        if run_id is None:
            row = db.execute("""SELECT e.metadata FROM experiments e JOIN current_experiments c
                USING (cohort, fingerprint) WHERE c.cohort=?""", (cohort,)).fetchone()
        else:
            row = db.execute("SELECT metadata FROM experiments WHERE cohort=? AND fingerprint=?",
                             (cohort, run_id)).fetchone()
    if row is None:
        raise HTTPException(404, detail="This experiment is unavailable in the local strategy database.")
    return json.loads(row[0])


@router.get("")
def catalog():
    with reader() as db:
        by_cohort = {}
        versions = {}
        if db is not None:
            records = db.execute("""SELECT e.cohort,e.metadata,n.stops,e.fingerprint=c.fingerprint
                FROM experiments e JOIN experiment_navigation n USING (cohort,fingerprint)
                JOIN current_experiments c ON c.cohort=e.cohort ORDER BY e.recorded_at DESC""")
            for cohort, metadata, stops, current in records:
                version = {**json.loads(metadata), **json.loads(stops)}
                version.setdefault("outlier_times", [])
                protocol = version.get("protocol", {})
                version["protocol_version"] = protocol.get("version")
                version["cadence"] = "five_minute" if protocol.get("bar_end_times") else "hourly"
                versions.setdefault(cohort, []).append(version)
                if current:
                    by_cohort[cohort] = version.copy()
        for cohort, latest in by_cohort.items():
            latest["versions"] = versions[cohort]
        return {"cohorts": sorted(by_cohort.values(), key=lambda item: item["evaluation_start"]),
                "missing_cohorts": [key for key in DIRECTORIES if key not in by_cohort]}


@router.get("/{cohort}/summary")
def strategy_summary(cohort: str, run_id: str | None = None):
    with reader() as db:
        meta = select_experiment(db, cohort, run_id)
        row = db.execute("SELECT summary FROM experiments WHERE cohort=? AND fingerprint=?",
                         (cohort, meta["fingerprint"])).fetchone()
        return {**meta, **json.loads(row[0])}


def selected_stop(cohort, as_of, run_id, reveal):
    try:
        timestamp = parse_timestamp(as_of).isoformat()
    except ValueError:
        raise HTTPException(422, detail="Choose a scan timestamp with a timezone offset.") from None
    with reader() as db:
        meta = select_experiment(db, cohort, run_id)
        sql = ("SELECT revealed FROM scan_stops" if reveal else "SELECT blind FROM scan_stops")
        row = db.execute(sql + " WHERE cohort=? AND fingerprint=? AND as_of=?",
                         (cohort, meta["fingerprint"], timestamp)).fetchone()
        if row is None:
            raise HTTPException(404, detail="Choose a time from this experiment's recorded scan stops.")
        return {**meta, **json.loads(row[0])}


@router.get("/{cohort}/scan")
def strategy_scan(cohort: str, as_of: str, run_id: str | None = None):
    return selected_stop(cohort, as_of, run_id, reveal=False)


def archive_hashes(directory):
    return tuple((name, hashlib.sha256((directory / name).read_bytes()).hexdigest()) for name in INPUT_FILES)


@lru_cache(maxsize=2)
def outlier_inputs(directory, hashes):
    bars, _, sessions, actions = read_inputs(directory)
    if archive_hashes(directory) != hashes:
        raise ValueError("Archive changed while reading the outlier candles.")
    return {(bar.symbol, bar.bar_start): bar for bar in bars}, sessions, actions


@router.get("/{cohort}/outlier-chart")
def outlier_chart(cohort: str, as_of: str, symbol: str, run_id: str):
    scan = selected_stop(cohort, as_of, run_id, reveal=False)
    outlier = next((item for item in scan.get("outliers", []) if item["symbol"] == symbol), None)
    if outlier is None:
        raise HTTPException(404, detail="Choose a recorded raw outlier at this scan.")
    directory = PRIVATE_DATA / DIRECTORIES[cohort]
    try:
        hashes = archive_hashes(directory)
        if dict(hashes) != scan["input_sha256"]:
            raise ValueError("Archive differs from the selected experiment.")
        index, sessions, actions = outlier_inputs(directory, hashes)
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        raise HTTPException(503, detail="The original price archive for this experiment could not be verified.") from None

    cutoff = parse_timestamp(scan["bar_end"])
    observed = parse_timestamp(scan["as_of"])
    bars = interval_bars(index, symbol, datetime.combine(cutoff.date(), OPEN, IST), cutoff, observed)
    if not bars:
        raise HTTPException(503, detail="The outlier lacks complete, available candles at this scan.")
    prior_session = next(((day, kind) for day, kind in reversed(sessions) if day < cutoff.date()), None)
    positive = outlier["excess_pp"] > 0
    level = None
    previous_day = None
    if prior_session and prior_session[1] == "regular":
        previous_day = prior_session[0]
        prior = interval_bars(index, symbol, datetime.combine(previous_day, OPEN, IST),
                              datetime.combine(previous_day, CLOSE, IST), observed)
        if prior:
            level = max(b.high for b in prior) if positive else min(b.low for b in prior)
    context = timeframe_context(index, symbol, sessions, observed, actions, cutoff=cutoff)
    meta = {key: scan[key] for key in ("cohort", "fingerprint", "recorded_at", "archive_revision",
            "as_of", "bar_end", "sources", "availability", "rule_versions", "input_sha256")}
    return {**meta, "symbol": symbol, "source": bars[-1].source, "bars": [chart_bar(b) for b in bars],
            "timeframes": context, "previous_session": previous_day.isoformat() if previous_day else None,
            "level": level, "direction": "resistance" if positive else "support",
            "reference_label": "Previous session high" if positive else "Previous session low"}


@router.get("/{cohort}/reveal")
def strategy_reveal(cohort: str, as_of: str, run_id: str | None = None):
    return selected_stop(cohort, as_of, run_id, reveal=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        result = refresh_archives(PRIVATE_DATA, DATABASE)
    except (OSError, sqlite3.Error, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"Could not build the strategy experiments: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
