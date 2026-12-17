"""Read-only ideas API. Outcomes stay hidden until an idea's window has closed and been graded."""

import json
import sqlite3
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StrictBool

from ..freshness import INTRADAY_STALE, intraday
from ..loader import IST, parse_timestamp
from ..session_cutoff import collection_deadline
from ..workspace_alerts import local_write
from . import agent, ledger
from . import evidence as ev

router = APIRouter(prefix="/api/ideas")


def loads(value):
    return json.loads(value) if value else None


def read_today(db, session):
    run = db.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 1").fetchone()
    analyses = db.execute("""SELECT a.* FROM analyses a JOIN (SELECT symbol, setup, max(id) AS id FROM analyses
        WHERE session=? GROUP BY symbol, setup) latest ON latest.id = a.id ORDER BY a.symbol""", (session,)).fetchall()
    ideas = db.execute("SELECT * FROM ideas WHERE session=? ORDER BY recorded_at", (session,)).fetchall()
    return run, analyses, ideas


FAILED_RUNS = {"scanner_failed": "Scanner failed: the latest chart scan priced too few stocks to look for ideas.",
               "error": "The ideas cycle stopped with an error.",
               "expired": "The session ended or the price data expired during the ideas check.",
               "no_scan_today": "No chart scan has been saved today, so no candidates could be checked."}


def last_completed(db):
    return db.execute("SELECT * FROM runs WHERE finished_at IS NOT NULL ORDER BY id DESC LIMIT 1").fetchone()


def activity_status(now, db=None):
    """The ideas job for the desk activity bar, from the latest worker run."""
    result = dict(state="unknown", message="Trade ideas has no recorded cycle yet.", started_at=None,
                  last_published_at=None, next_at=None)
    try:
        if db is None:
            with ledger.read_only() as owned:
                return activity_status(now, owned) if owned is not None else result
        run = db.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 1").fetchone()
        if run is not None and run["finished_at"] is None:
            prior = last_completed(db)
            if prior:
                result["last_published_at"] = prior["finished_at"]
    except (sqlite3.Error, OSError, ValueError):
        return {**result, "state": "error", "message": "The saved trade ideas status could not be read."}
    if run is None:
        return result
    if run["started_at"][:10] != now.date().isoformat():
        return {**result, "state": "stale", "message": "The latest ideas cycle is from an earlier day.",
                "last_published_at": run["finished_at"] or result["last_published_at"]}
    if run["finished_at"] is None:
        if now >= min(collection_deadline(now), parse_timestamp(run["started_at"]) + INTRADAY_STALE):
            return {**result, "state": "interrupted", "message": "The last ideas check did not finish."}
        return {**result, "state": "running", "message": "Ideas cycle in progress.", "started_at": run["started_at"]}
    if run["status"] in FAILED_RUNS:
        return {**result, "state": "error", "message": FAILED_RUNS[run["status"]], "last_published_at": run["finished_at"]}
    if run["data_cutoff"] and now > parse_timestamp(run["data_cutoff"]) + INTRADAY_STALE:
        return {**result, "state": "stale", "message": "Ideas use older prices. Reanalyze when you need a new check.",
                "last_published_at": run["finished_at"]}
    if loads(run["errors"]):
        return {**result, "state": "partial", "message": "Some ideas could not be analyzed.",
                "last_published_at": run["finished_at"]}
    return {**result, "state": "complete", "last_published_at": run["finished_at"],
            "message": f"Ideas cycle complete: {run['candidates']} candidates, {run['ai_calls']} analysed."}


def ideas_freshness(run, now, worker):
    block = intraday(now, cutoff=run["data_cutoff"] if run else None, finished=run["finished_at"] if run else None,
                     worker=worker, label="Ideas check", start_hint="Choose Reanalyze to run it.")
    block["next_expected"] = None
    if block["state"] == "stale":
        block["reason"] = ("Checking the latest saved prices." if worker.get("state") == "running" else
                           "These ideas use older prices. Choose Reanalyze for a new check.")
    if block["state"] == "not_started":
        block["reason"] = "Ideas run on demand. Choose Reanalyze once today's chart scan is available."
    if run and run["status"] in FAILED_RUNS and run["started_at"][:10] == now.date().isoformat() \
            and block["state"] not in ("market_closed", "updating"):
        block = {**block, "state": "failed", "reason": FAILED_RUNS[run["status"]]}
    return block


def links(pack):
    """Source links carried by the evidence pack (filings, news items, the ban list), for the idea card."""
    found = {}
    for item in ev.walk(pack or {}):
        value, source = item.get("value"), item.get("source") or ""
        nested = value.get("item") if isinstance(value, dict) and isinstance(value.get("item"), dict) else value
        url = nested.get("url") if isinstance(nested, dict) else None
        if isinstance(url, str) and url.startswith(("https://", "http://")):
            found[url] = {"label": nested.get("title") or source, "url": url, "as_of": item.get("as_of")}
        elif source.startswith(("https://", "http://")):
            found[source] = {"label": source.split("/")[-1] or source, "url": source, "as_of": item.get("as_of")}
    return list(found.values())


def today_counts(db, session):
    candidates = db.execute("SELECT count(DISTINCT symbol) FROM evidence WHERE substr(data_cutoff,1,10)=?",
                            (session,)).fetchone()[0]
    analysed = db.execute("SELECT count(*) FROM analyses WHERE session=?", (session,)).fetchone()[0]
    reused = db.execute("SELECT coalesce(sum(cache_skips),0) FROM runs WHERE substr(started_at,1,10)=?",
                        (session,)).fetchone()[0]
    ideas = db.execute("SELECT count(*) FROM ideas WHERE session=?", (session,)).fetchone()[0]
    return {"candidates": candidates, "analysed": analysed, "reused": reused, "ideas": ideas}


def analysis_view(db, a):
    row = db.execute("SELECT pack FROM evidence WHERE symbol=? AND data_cutoff=? LIMIT 1",
                     (a["symbol"], a["data_cutoff"])).fetchone()
    view = {k: (loads(a[k]) if k in ("output", "tool_calls") else a[k]) for k in a.keys()}
    return {**view, "sources": links(loads(row["pack"])) if row else []}


def scorecard(db):
    version = (ledger.GRADING_VERSION,)
    outcomes = [json.loads(r["outcome"]) for r in db.execute(
        "SELECT outcome FROM outcomes WHERE grading_version=?", version)]
    compare = [{"ai": json.loads(r["ai"]), "rule": json.loads(r["rule"])}
               for r in db.execute("SELECT ai, rule FROM comparisons WHERE grading_version=?", version)]
    return ledger.scorecard(outcomes, compare)


@router.get("")
def ideas_today():
    now = datetime.now(IST)
    session = now.date().isoformat()
    try:
        with ledger.read_only() as db:
            engine, model = ledger.engine_choice(db)
            if db is None:
                return {"session": session, "ai_enabled": False, "engine": engine, "model": model, "run": None,
                        "analyses": [], "ideas": [], "scorecard": ledger.scorecard([], []),
                        "playbook_version": agent.PLAYBOOK_VERSION,
                        "today": {"candidates": 0, "analysed": 0, "reused": 0, "ideas": 0},
                        "freshness": ideas_freshness(None, now, activity_status(now, db))}
            run, analyses, ideas = read_today(db, session)
            shown = last_completed(db) if run is not None and run["finished_at"] is None else run
            return {
                "session": session, "ai_enabled": ledger.ai_enabled(db), "playbook_version": agent.PLAYBOOK_VERSION,
                "engine": engine, "model": model, "today": today_counts(db, session),
                "freshness": ideas_freshness(shown, now, activity_status(now, db)),
                "run": {**dict(run), "errors": loads(run["errors"]), "detail": loads(run["detail"])} if run else None,
                "analyses": [analysis_view(db, a) for a in analyses],
                # Live ideas: no outcome is revealed while the idea can still play out.
                "ideas": [{**{k: i[k] for k in i.keys() if k != "idea"}, "idea": loads(i["idea"])} for i in ideas],
                "scorecard": scorecard(db),
            }
    except (sqlite3.Error, OSError, ValueError):
        raise HTTPException(503, detail="The local ideas store could not be read.") from None


@router.get("/ledger")
def ideas_ledger(limit: int = 100):
    try:
        with ledger.read_only() as db:
            if db is None:
                return {"ideas": [], "scorecard": ledger.scorecard([], [])}
            rows = db.execute("""SELECT i.*, o.outcome, o.graded_at, o.grading_version FROM ideas i LEFT JOIN outcomes o ON o.idea_id=i.id
                ORDER BY i.recorded_at DESC LIMIT ?""", (max(1, min(limit, 500)),)).fetchall()
            return {"ideas": [{"id": r["id"], "symbol": r["symbol"], "session": r["session"], "setup": r["setup"],
                               "direction": r["direction"], "recorded_at": r["recorded_at"],
                               "data_cutoff": r["data_cutoff"], "idea": loads(r["idea"]),
                               "status": "graded" if r["outcome"] else "open",
                               "outcome": loads(r["outcome"]), "graded_at": r["graded_at"],
                               "grading_version": r["grading_version"]} for r in rows],
                    "scorecard": scorecard(db)}
    except (sqlite3.Error, OSError, ValueError):
        raise HTTPException(503, detail="The local ideas store could not be read.") from None


class AiSetting(BaseModel):
    ai_enabled: StrictBool | None = None
    engine: str | None = None
    model: str | None = None


def settings_view(db):
    engine, model = ledger.engine_choice(db)
    return {"ai_enabled": ledger.ai_enabled(db), "engine": engine, "model": model, "engines": agent.engine_options()}


@router.get("/settings")
def ideas_settings_read():
    try:
        with ledger.read_only() as db:
            return settings_view(db)
    except (sqlite3.Error, OSError):
        raise HTTPException(503, detail="The local ideas store could not be read.") from None


@router.post("/settings", dependencies=[Depends(local_write)])
def ideas_settings(body: AiSetting):
    """The owner's engine preferences. An AI run also needs a separate explicit request."""
    options = {e["id"]: {m["id"] for m in e["models"]} for e in agent.engine_options()}
    if body.engine is not None and body.engine not in options:
        raise HTTPException(422, detail="Choose Claude or ChatGPT.")
    try:
        with ledger.connect() as db:
            now = datetime.now(IST)
            engine = body.engine or ledger.engine_choice(db)[0]
            if body.model and body.model not in options[engine]:
                raise HTTPException(422, detail="That model is not offered for this engine.")
            if body.ai_enabled is not None:
                ledger.set_ai_enabled(db, body.ai_enabled, now)
            if body.engine is not None:
                ledger.set_setting(db, "engine", body.engine, now)
                ledger.set_setting(db, "model", body.model or "", now)
            elif body.model is not None:
                ledger.set_setting(db, "model", body.model, now)
            return settings_view(db)
    except (sqlite3.Error, OSError):
        raise HTTPException(503, detail="The local ideas store could not be saved.") from None
