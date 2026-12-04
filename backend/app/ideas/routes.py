"""Read-only ideas API. Outcomes stay hidden until an idea's window has closed and been graded."""

import json
import sqlite3
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StrictBool

from ..loader import IST
from ..workspace_alerts import local_write
from . import agent, ledger

router = APIRouter(prefix="/api/ideas")


def loads(value):
    return json.loads(value) if value else None


def read_today(db, session):
    run = db.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 1").fetchone()
    analyses = db.execute("""SELECT a.* FROM analyses a JOIN (SELECT symbol, setup, max(id) AS id FROM analyses
        WHERE session=? GROUP BY symbol, setup) latest ON latest.id = a.id ORDER BY a.symbol""", (session,)).fetchall()
    ideas = db.execute("SELECT * FROM ideas WHERE session=? ORDER BY recorded_at", (session,)).fetchall()
    return run, analyses, ideas


def scorecard(db):
    outcomes = [json.loads(r["outcome"]) for r in db.execute("SELECT outcome FROM outcomes")]
    compare = [{"ai": json.loads(r["ai"]), "rule": json.loads(r["rule"])}
               for r in db.execute("SELECT ai, rule FROM comparisons")]
    return ledger.scorecard(outcomes, compare)


@router.get("")
def ideas_today():
    now = datetime.now(IST)
    session = now.date().isoformat()
    try:
        with ledger.read_only() as db:
            if db is None:
                return {"session": session, "ai_enabled": False, "run": None, "analyses": [], "ideas": [],
                        "scorecard": ledger.scorecard([], []), "playbook_version": agent.PLAYBOOK_VERSION}
            run, analyses, ideas = read_today(db, session)
            return {
                "session": session, "ai_enabled": ledger.ai_enabled(db), "playbook_version": agent.PLAYBOOK_VERSION,
                "run": {**dict(run), "errors": loads(run["errors"]), "detail": loads(run["detail"])} if run else None,
                "analyses": [{k: (loads(a[k]) if k in ("output", "tool_calls") else a[k]) for k in a.keys()}
                             for a in analyses],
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
            rows = db.execute("""SELECT i.*, o.outcome, o.graded_at FROM ideas i LEFT JOIN outcomes o ON o.idea_id=i.id
                ORDER BY i.recorded_at DESC LIMIT ?""", (max(1, min(limit, 500)),)).fetchall()
            return {"ideas": [{"id": r["id"], "symbol": r["symbol"], "session": r["session"], "setup": r["setup"],
                               "direction": r["direction"], "recorded_at": r["recorded_at"],
                               "data_cutoff": r["data_cutoff"], "idea": loads(r["idea"]),
                               "status": "graded" if r["outcome"] else "open",
                               "outcome": loads(r["outcome"]), "graded_at": r["graded_at"]} for r in rows],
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
    """The owner's consent for background AI analysis (off until switched on) and the engine and model to use."""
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
