"""Reanalyze saved cash prices, paper observations or ideas on an explicit local request."""

from contextlib import closing, contextmanager
from datetime import date, datetime
import fcntl
import json
import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StrictBool

from . import live_scanner as live, paper_trial, sector_data, workspace_activity, workspace_alerts
from .freshness import INTRADAY_STALE, MIN_COVERAGE, scan_coverage, market_open
from .ideas import ledger, on_demand
from .kite_capture_data import CASH_FEED, INTERVAL
from .live_session_recheck import reconstruct_inputs
from .loader import IST, parse_timestamp
from .session_cutoff import CollectionEnded, collection_deadline


router = APIRouter(prefix="/api/workspace/reanalyze", dependencies=[Depends(workspace_alerts.local_write)])


def clock():
    return datetime.now(IST)


def load_reanalysis(path, scan, now):
    """Only the unpinned desk can use a review of the exact currently selected capture."""
    if not scan.get("as_of"):
        return scan
    row = live.read_row(path, "manual_chart_review", """
        SELECT payload FROM manual_chart_review WHERE source_as_of=? AND finished_at<=?""",
        (scan["as_of"], live.timestamp(now)))
    if not row:
        return scan
    reviewed = json.loads(row[0])
    if reviewed["bar_end"] != scan["bar_end"] or reviewed["as_of"] != scan["as_of"]:
        raise ValueError("The review and the selected capture differ.")
    return live.live_state(reviewed, now)


@contextmanager
def manual_run(store, job, message):
    """Coalesce overlapping requests across browser tabs and server processes."""
    store.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with store.with_suffix(".reanalyze.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise HTTPException(409, "This analysis is already running.") from None
        conflict = None
        with workspace_activity.worker_activity(store, job, clock) as phase:
            phase("running", message)
            try:
                yield
            except (HTTPException, BlockingIOError) as exc:
                # A competing automatic publication is not a failed scan.
                conflict = exc
        if conflict is not None:
            raise conflict


def source_scan(path, now):
    from .session_scanner import current
    if now >= collection_deadline(now):
        raise HTTPException(409, "Analysis stopped for the day at 15:30 IST.")
    if current(path.with_suffix(".session.sock")) is not None:
        raise HTTPException(409, "Session-only charts update automatically. Saved price reviews, paper tests and ideas are paused.")
    scan = live.latest_scan(path, now)
    if scan.get("session_date") != now.date().isoformat():
        raise HTTPException(409, "Waiting for today’s first completed scan. Check the scanner login.")
    if scan.get("source") != CASH_FEED or scan["rule_version"] != live.RULE or scan.get("replay_origin"):
        raise HTTPException(409, "A current Kite collector capture is required for this review.")
    coverage = scan_coverage(scan)
    if not coverage or coverage["done"] < MIN_COVERAGE * coverage["total"]:
        raise HTTPException(409, "Too few stocks have prices. Wait for the next completed scan.")
    return scan


def rebuild(path, source):
    """Pin versions of both sessions to the original receipt times, even after corrections."""
    from .sector_moves import with_sector_moves

    cutoff, observed = parse_timestamp(source["bar_end"]), parse_timestamp(source["as_of"])
    prior = date.fromisoformat(source["previous_session"]) if source["previous_session"] else None
    reference = source.get("previous_session_evidence") or {}
    evidence = reference.get("stock_cas")
    if prior and (prior >= cutoff.date() or reference.get("session_date") != prior.isoformat()):
        raise ValueError("Invalid previous session.")
    if evidence and (evidence["trade_date"] != source["previous_session"]
                     or parse_timestamp(evidence["observed_at"]) > observed):
        raise ValueError("Invalid auction reference.")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        raw = db.execute("SELECT as_of,bar_end,prices,receipts FROM workspace_scans WHERE as_of=?",
                         (source["as_of"],)).fetchone()
        inputs = reconstruct_inputs(db, raw, source, prior, evidence) if raw else None
    if not inputs or len(inputs["prices"]) < MIN_COVERAGE * len(source["coverage"]):
        raise ValueError("The saved inputs are incomplete.")
    prices = inputs.pop("prices")
    snapshot, ranked = live.assemble_snapshot(
        cutoff, observed, prior, **inputs, actions=source["corporate_actions"],
        previous_evidence=reference or None, market_context=source["relative_moves"]["market"])
    snapshot = with_sector_moves(path, snapshot, classification_cutoff=clock())
    return snapshot, ranked, prices, inputs["input_batches"]


def publish(path, source, snapshot, ranked, prices, batches):
    """Keep a single display snapshot. Paper and historical reads use the original ledger."""
    cutoff, observed = parse_timestamp(source["bar_end"]), parse_timestamp(source["as_of"])
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        newest = db.execute("SELECT as_of FROM workspace_scans ORDER BY bar_end DESC,as_of DESC LIMIT 1").fetchone()
        if not newest or newest[0] != source["as_of"]:
            raise HTTPException(409, "A newer capture arrived during analysis. Open the latest scan.")
        live.add_chart_context(db, snapshot, batches, cutoff, observed)
        finished = clock()
        if finished >= collection_deadline(observed) or finished < observed:
            raise HTTPException(409, "The session ended before reanalysis finished.")
        # Alert publication uses the real recheck time. The scanner's stale-candle,
        # candle-identity and prior-watch guards apply equally to manual reviews.
        eligible = ranked if snapshot["corporate_actions"]["status"] == "checked" else []
        workspace_alerts.process_scan(db, dict(snapshot, as_of=live.timestamp(finished)), eligible, prices)
        db.execute("""CREATE TABLE IF NOT EXISTS manual_chart_review(
            id INTEGER PRIMARY KEY CHECK(id=1), source_as_of TEXT, finished_at TEXT, payload TEXT)""")
        db.execute("""INSERT OR REPLACE INTO manual_chart_review VALUES (1,?,?,?)""",
                   (source["as_of"], live.timestamp(finished), json.dumps(snapshot, allow_nan=False)))
    return finished


@router.post("/charts")
def reanalyze_charts():
    path = live.DATABASE
    now = clock()
    try:
        source = source_scan(path, now)
        if workspace_activity.job_status(path, "charts", now)["state"] == "running":
            raise HTTPException(409, "A new chart scan is already running. Its results will appear here.")
        with manual_run(path, "charts", "Reanalyzing saved candles, relative moves and alert levels."):
            if market_open(now):
                sector_data.ensure_sector_roster(path, clock=clock)
            snapshot, ranked, prices, batches = rebuild(path, source)
            finished = publish(path, source, snapshot, ranked, prices, batches)
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        raise HTTPException(503, "Could not verify the saved candles. Wait for the next completed scan.") from None

    cutoff = parse_timestamp(source["bar_end"])
    stale = finished >= cutoff + INTERVAL
    message = f"Reanalyzed charts and moves through {cutoff:%H:%M} IST."
    message += " Alerts paused for older candles." if stale else " Alert levels checked."
    sectors = snapshot["relative_moves"]["sector_coverage"]
    no_sectors = bool(sectors["total"]) and sectors["status"] == "unavailable"
    if no_sectors:
        message += " Sector comparisons unavailable."
    return dict(job="charts", state="partial" if stale or no_sectors or snapshot["state"] == "partial" else "complete",
                data_cutoff=source["bar_end"], finished_at=live.timestamp(finished), message=message)


@router.post("/paper")
def reanalyze_paper():
    path = paper_trial.LEDGER
    now = clock()
    try:
        source = source_scan(live.DATABASE, now)
        if workspace_activity.research_status(path, "paper", now)["state"] == "running":
            raise HTTPException(409, "A paper-test evaluation is already running.")
        with manual_run(path, "paper", "Rechecking paper outcomes against saved prices."):
            paper_trial.run_once(cash_path=live.DATABASE, ledger_path=path, now=clock, deadline=collection_deadline(now))
            finished = clock()
    except CollectionEnded:
        raise HTTPException(409, "Paper evaluation stopped at 15:30 IST.") from None
    except BlockingIOError:
        raise HTTPException(409, "A paper-test evaluation is already running.") from None
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        raise HTTPException(503, "The paper-test ledger could not be evaluated.") from None
    return dict(job="paper", state="partial" if source["state"] in {"stale", "partial"} else "complete",
                finished_at=live.timestamp(finished), data_cutoff=source["bar_end"],
                message="Rechecked saved paper signals and 30-minute outcomes.")


class IdeasRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    use_ai: StrictBool = False


@router.post("/ideas")
def reanalyze_ideas(request: IdeasRequest = IdeasRequest()):
    now = clock()
    try:
        scan = source_scan(live.DATABASE, now)
        cutoff = parse_timestamp(scan["bar_end"])
        if not market_open(now) or now >= cutoff + INTERVAL:
            raise HTTPException(409, "Ideas need fresh prices. Wait for the next completed chart scan.")
        deadline = min(collection_deadline(now), cutoff + INTRADAY_STALE)
        with manual_run(ledger.STORE, "ideas", "Checking trade ideas from saved prices."):
            result = on_demand.check(scan, now, clock, deadline, request.use_ai)
            finished = clock()
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        raise HTTPException(503, "The local ideas check could not finish.") from None
    if result["status"] == "expired":
        raise HTTPException(409, "The session ended or the price data expired during the ideas check.")
    if result["status"] != "ok":
        raise HTTPException(503, "Could not evaluate the saved evidence for trade ideas.")
    message = f"Checked local filters. {len(result['candidates'])} candidates."
    if request.use_ai:
        message += f" Attempted {result['ai_calls']} AI reviews and reused {result['cache_skips']} cached checks."
        if result["errors"]:
            message += " Some AI reviews failed. Check the selected subscription login."
    else:
        message += " No AI used."
    return dict(job="ideas", state="partial" if result["errors"] else "complete", message=message,
                finished_at=live.timestamp(finished), data_cutoff=scan["bar_end"])
