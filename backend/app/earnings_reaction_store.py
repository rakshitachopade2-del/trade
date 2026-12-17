"""Versioned, offline earnings research in the morning brief's private SQLite database."""

import argparse
from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from statistics import median

from fastapi import APIRouter, HTTPException

from . import earnings_reaction as reaction
from .earnings_release_sources import filing_slots
from .exchange_brief import connect, database
from .loader import IST, parse_timestamp

router = APIRouter()
INPUT_DIR = Path(__file__).resolve().parents[2] / "private-data" / "earnings-reaction"
AS_OF = "2026-04-30T23:59:59+05:30"
STUDY = "three-company-eight-quarter-v1"
SYMBOLS = ("HDFCBANK", "INFY", "TCS")
PERIODS = ("2024-03-31", "2024-06-30", "2024-09-30", "2024-12-31",
           "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31")
PROFIT_METRIC = "Profit attributable to owners of the parent"
SCHEMA = """
CREATE TABLE IF NOT EXISTS reaction_inputs (
    digest TEXT PRIMARY KEY, kind TEXT NOT NULL, metadata TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reaction_filings (
    input_id TEXT REFERENCES reaction_inputs, symbol TEXT, period_end TEXT,
    released_at TEXT, data TEXT NOT NULL, PRIMARY KEY(input_id, symbol, period_end)
);
CREATE TABLE IF NOT EXISTS reaction_financials (
    input_id TEXT, symbol TEXT, period_end TEXT, metric TEXT, scope TEXT, unit TEXT,
    value REAL NOT NULL, prior_year_value REAL, available_at TEXT NOT NULL, data TEXT NOT NULL,
    PRIMARY KEY(input_id, symbol, period_end, metric, scope, unit),
    FOREIGN KEY(input_id, symbol, period_end) REFERENCES reaction_filings
);
CREATE TABLE IF NOT EXISTS reaction_prices (
    input_id TEXT REFERENCES reaction_inputs, symbol TEXT, session TEXT,
    open REAL NOT NULL, close REAL NOT NULL, data TEXT NOT NULL, PRIMARY KEY(input_id, symbol, session)
);
CREATE TABLE IF NOT EXISTS reaction_sessions (
    input_id TEXT REFERENCES reaction_inputs, session TEXT, kind TEXT NOT NULL,
    data TEXT NOT NULL, PRIMARY KEY(input_id, session)
);
CREATE TABLE IF NOT EXISTS reaction_actions (
    input_id TEXT REFERENCES reaction_inputs, ordinal INTEGER, symbol TEXT NOT NULL,
    ex_date TEXT NOT NULL, data TEXT NOT NULL, PRIMARY KEY(input_id, ordinal)
);
CREATE TABLE IF NOT EXISTS reaction_eligibility (
    input_id TEXT REFERENCES reaction_inputs, symbol TEXT, period_end TEXT,
    data TEXT NOT NULL, PRIMARY KEY(input_id, symbol, period_end)
);
CREATE TABLE IF NOT EXISTS reaction_sources (
    input_id TEXT REFERENCES reaction_inputs, source_id TEXT, data TEXT NOT NULL,
    PRIMARY KEY(input_id, source_id)
);
CREATE TABLE IF NOT EXISTS reaction_studies (
    id TEXT PRIMARY KEY, study TEXT NOT NULL, rule_version TEXT NOT NULL, as_of TEXT NOT NULL,
    release_input TEXT REFERENCES reaction_inputs, market_input TEXT REFERENCES reaction_inputs,
    saved_at TEXT NOT NULL, summary TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reaction_outcomes (
    study_id TEXT REFERENCES reaction_studies, symbol TEXT, period_end TEXT, data TEXT NOT NULL,
    PRIMARY KEY(study_id, symbol, period_end)
);
"""


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False)


def digest(value):
    return sha256(encode(value).encode()).hexdigest()


def insert_input(db, key, kind, payload, arrays):
    if db.execute("SELECT 1 FROM reaction_inputs WHERE digest=?", (key,)).fetchone():
        return False
    metadata = {k: v for k, v in payload.items() if k not in arrays}
    db.execute("INSERT INTO reaction_inputs VALUES(?,?,?)", (key, kind, encode(metadata)))
    return True


def store_filings(db, key, payload):
    if insert_input(db, key, "filings", payload, {"events"}):
        db.executemany("INSERT INTO reaction_filings VALUES(?,?,?,?,?)", (
            (key, r["symbol"], r["period_end"], r["released_at"], encode(r)) for r in filing_slots(payload)))
        db.executemany("INSERT INTO reaction_financials VALUES(?,?,?,?,?,?,?,?,?,?)", (
            (key, r["symbol"], r["period_end"], f["metric"], f["scope"], f["unit"],
             f["value"], f.get("prior_year_value"), f["available_at"], encode(f))
            for r in payload["events"] for f in r.get("fundamentals", [])))


def store_market(db, key, payload):
    if not insert_input(db, key, "market", payload, {"prices", "actions", "sessions", "eligibility", "sources"}):
        return
    db.executemany("INSERT INTO reaction_prices VALUES(?,?,?,?,?,?)", (
        (key, r["symbol"], r["session"], r["open"], r["close"], encode(r)) for r in payload["prices"]))
    db.executemany("INSERT INTO reaction_sessions VALUES(?,?,?,?)", (
        (key, r["date"], r["kind"], encode(r)) for r in payload["sessions"]))
    db.executemany("INSERT INTO reaction_actions VALUES(?,?,?,?,?)", (
        (key, i, r["symbol"], r["ex_date"], encode(r)) for i, r in enumerate(payload["actions"])))
    db.executemany("INSERT INTO reaction_eligibility VALUES(?,?,?,?)", (
        (key, r["symbol"], r["period_end"], encode(r)) for r in payload["eligibility"]))
    db.executemany("INSERT INTO reaction_sources VALUES(?,?,?)", (
        (key, r["source_id"], encode(r)) for r in payload["sources"]))


def reported_profit_groups(events):
    """Within-company first closes grouped by year-over-year change in the filed profit line."""
    result = {}
    for symbol in SYMBOLS:
        buckets = {key: [] for key in ("higher", "lower", "flat", "not_comparable", "unknown")}
        for event in (e for e in events if e["symbol"] == symbol):
            label = "unknown"
            facts = [f for f in event.get("fundamentals", []) if
                     (f["metric"], f["scope"], f["unit"]) == (PROFIT_METRIC, "Consolidated", "INR crore")]
            if len(facts) == 1 and facts[0].get("prior_year_value") is not None:
                fact = facts[0]
                period = event["period_end"]
                prior_period = str(int(period[:4]) - 1) + period[4:]
                if (fact["period_end"] == period and fact.get("prior_year_period_end") == prior_period
                        and event.get("released_at")
                        and parse_timestamp(fact["available_at"]) <= parse_timestamp(event["released_at"])):
                    a, b = fact["value"], fact["prior_year_value"]
                    if fact.get("comparison_caution"):
                        label = "not_comparable"
                    else:
                        label = "higher" if a > b else "lower" if a < b else "flat"
            first = next((d for d in event["days"] if d["day"] == 1), None)
            buckets[label].append(first["stock_pct"] if first else None)
        result[symbol] = {}
        for label, values in buckets.items():
            known = [v for v in values if v is not None]
            result[symbol][label] = dict(quarters=len(values), measured=len(known), up=sum(v > 0 for v in known),
                                         down=sum(v < 0 for v in known), flat=known.count(0),
                                         median_stock_pct=median(known) if known else None)
    return result


def score(filings, market, as_of):
    roster = {(s, q) for s in SYMBOLS for q in PERIODS}
    events = filing_slots(filings)
    if len(events) != len(roster) or {(e["symbol"], e["period_end"]) for e in events} != roster:
        raise ValueError("Every selected company and quarter requires a filing or an explicit missing record.")
    sources = {r["source_id"] for r in market["sources"]}
    for kind in ("prices", "sessions", "actions", "action_coverage"):
        if any(r["source_id"] not in sources for r in market[kind]):
            raise ValueError(f"Unidentified market source in {kind}.")
    for row in market["eligibility"]:
        if row.get("source_id") not in sources and not (
            row.get("eligible") is False and row.get("event_date") is None
            and row.get("reason") == "missing_release_time"
        ):
            raise ValueError("Unidentified options eligibility source.")
    dates = [r["date"] for r in market["sessions"]]
    if not dates:
        raise ValueError("The exchange calendar is empty.")
    covered = {r["symbol"] for r in market["action_coverage"]
               if r["from"] <= min(dates) and r["to"] >= max(dates)}
    if not set(SYMBOLS) <= covered:
        raise ValueError("The corporate-action search does not cover the study calendar for all companies.")
    prices = [dict(p, date=p["session"]) for p in market["prices"]]
    witness = {(r["symbol"], r["period_end"]): r for r in market["eligibility"]}
    eligible = set()
    for event in events:
        key = event["symbol"], event["period_end"]
        if not event["released_at"] or key not in witness:
            continue
        release = parse_timestamp(event["released_at"])
        row = witness[key]
        day = release.date().isoformat()
        if row["event_date"] != day:
            raise ValueError("A release date changed. Rebuild the market bundle with the revised filings.")
        if (row["eligible"] is True and row["witness_session"] < day <= row["expiry"]
                and parse_timestamp(row["available_at"]) <= release):
            eligible.add(key)
    result = reaction.evaluate_reactions(events, prices, market["sessions"], market["actions"], eligible, as_of)
    result["by_profit_change"] = reported_profit_groups(result["events"])
    return result


def save_study(filings, market, path, as_of=AS_OF):
    release_id, market_id = digest(filings), digest(market)
    run_id = digest([STUDY, reaction.RULE_VERSION, as_of, release_id, market_id])
    with closing(connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA)
        # Serialize writers before checking the cache so concurrent retries score once.
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM reaction_studies WHERE id=?", (run_id,)).fetchone():
            return run_id, True
        store_filings(db, release_id, filings)
        store_market(db, market_id, market)
        report = score(filings, market, as_of)
        saved_at = datetime.now(IST).isoformat(timespec="microseconds")
        summary = {k: v for k, v in report.items() if k != "events"}
        db.execute("INSERT INTO reaction_studies VALUES(?,?,?,?,?,?,?,?)",
                   (run_id, STUDY, reaction.RULE_VERSION, as_of, release_id, market_id, saved_at, encode(summary)))
        db.executemany("INSERT INTO reaction_outcomes VALUES(?,?,?,?)", (
            (run_id, e["symbol"], e["period_end"], encode(e)) for e in report["events"]))
        return run_id, False


def load_study(path):
    """The web endpoint only reads committed local records, even on a fresh installation."""
    if not path.is_file():
        return None
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)) as db, db:
        db.execute("BEGIN")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='reaction_studies'").fetchone():
            return None
        row = db.execute("""SELECT id, saved_at, release_input, market_input, summary FROM reaction_studies
                            WHERE study=? AND rule_version=? AND as_of=?
                            ORDER BY saved_at DESC, id DESC LIMIT 1""", (STUDY, reaction.RULE_VERSION, AS_OF)).fetchone()
        if row is None:
            return None
        events = [json.loads(r[0]) for r in db.execute(
            "SELECT data FROM reaction_outcomes WHERE study_id=? ORDER BY symbol,period_end DESC", (row[0],))]
        return dict(json.loads(row[4]), id=row[0], study=STUDY, saved_at=row[1], release_input=row[2],
                    market_input=row[3], events=events)


@router.get("/api/research/earnings-reactions")
def earnings_reactions():
    try:
        report = load_study(database())
    except (sqlite3.Error, ValueError, OSError):
        raise HTTPException(503, detail="The saved earnings study could not be read.") from None
    return {"status": "ready" if report else "not_run", "report": report}


@router.get("/api/workspace/earnings-context")
def earnings_context():
    """Only grouped observations from the verified, independent daily archive."""
    from . import earnings_runup

    try:
        return earnings_runup.report(datetime.now(IST), directory=INPUT_DIR, database=database())
    except (sqlite3.Error, ValueError, OSError, TypeError, KeyError, IndexError, ArithmeticError):
        raise HTTPException(503, detail="The local earnings study could not be verified.") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=INPUT_DIR, help="Local normalized source bundle")
    args = parser.parse_args()
    try:
        filings = json.loads((args.directory / "releases.json").read_bytes())
        market = json.loads((args.directory / "prices.json").read_bytes())
        key, reused = save_study(filings, market, database())
    except (OSError, KeyError, TypeError, ValueError, sqlite3.Error) as exc:
        parser.exit(1, f"Unable to save the earnings study: {exc}\n")
    print(encode({"study": STUDY, "run_id": key, "cache_hit": reused, "database": str(database())}))


if __name__ == "__main__":
    main()
