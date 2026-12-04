"""Persist user watch levels and detect changes only on fresh, completed cash candles."""

import math
import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from .kite_capture_data import CASH_FEED, DATABASE
from .loader import IST, parse_timestamp

router = APIRouter(prefix="/api/workspace")
VERSION = "cash-watch-zones-v1"
MANUAL_TOLERANCE = 0.0025
BAR = timedelta(minutes=5)


def local_write(request: Request):
    # Mutations are intended for the local UI. Vite forwards its original Host to the API.
    if request.url.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise HTTPException(403, detail="Open this desk using its loopback address.")
    origin = request.headers.get("origin")
    if origin and (urlsplit(origin).scheme not in {"http", "https"}
                   or urlsplit(origin).netloc != request.headers.get("host")
                   or urlsplit(origin).hostname not in {"127.0.0.1", "localhost", "::1"}):
        raise HTTPException(403, detail="Use the research desk on this computer to make changes.")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, detail="Open the local research desk to make changes.")


def create_tables(db):
    # Avoid executescript: the caller may already be publishing a scan in a transaction.
    db.execute("""CREATE TABLE IF NOT EXISTS watch_levels (
        id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT NOT NULL, price REAL NOT NULL,
        direction TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(symbol, price, direction))""")
    db.execute("""CREATE TABLE IF NOT EXISTS watch_events (
        id INTEGER PRIMARY KEY, symbol TEXT NOT NULL, price REAL NOT NULL, level REAL NOT NULL,
        direction TEXT NOT NULL, origin TEXT NOT NULL, observed_at TEXT NOT NULL,
        bar_end TEXT NOT NULL, rule_version TEXT NOT NULL, watch_key TEXT NOT NULL,
        UNIQUE(watch_key, bar_end))""")
    db.execute("""CREATE TABLE IF NOT EXISTS watch_states (
        watch_key TEXT PRIMARY KEY, symbol TEXT NOT NULL, direction TEXT NOT NULL,
        boundary REAL NOT NULL, active INTEGER NOT NULL, bar_end TEXT NOT NULL)""")


@contextmanager
def database():
    try:
        DATABASE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.close(os.open(DATABASE, os.O_RDWR | os.O_CREAT, 0o600))
        with closing(sqlite3.connect(DATABASE, timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            create_tables(db)
            yield db
    except (sqlite3.Error, OSError):
        raise HTTPException(503, detail="The private watch-level database is unavailable.") from None


Symbol = Annotated[str, StringConstraints(max_length=32,
                                          pattern=r"^[A-Z0-9][A-Z0-9.&-]*$")]


class WatchLevel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: Symbol
    price: float = Field(strict=True, gt=0, allow_inf_nan=False)
    direction: Literal["support", "resistance"]

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_symbol(cls, value):
        return value.strip().upper() if isinstance(value, str) else value


@router.get("/alerts")
def alerts():
    with database() as db:
        levels = db.execute("SELECT id, symbol, price, direction, created_at FROM watch_levels ORDER BY id DESC")
        events = db.execute("""SELECT id, symbol, price, level, direction, origin, observed_at, bar_end, rule_version
                               FROM watch_events ORDER BY id DESC LIMIT 100""")
        result = {"levels": [dict(row) for row in levels], "events": [{**dict(row), "source": CASH_FEED} for row in events],
                  "rule_version": VERSION}
    return {**result, "freshness": scanner_alert_freshness()}


def scanner_alert_freshness():
    # Alerts need fresh scanner prices, so they share the scanner's freshness.
    from .freshness import chart_freshness, paused_alerts
    from .live_scanner import latest_scan

    now = datetime.now(IST)
    try:
        return paused_alerts(chart_freshness(latest_scan(DATABASE, now), now))
    except (sqlite3.Error, OSError, ValueError):
        return None


@router.post("/levels", dependencies=[Depends(local_write)])
def add_level(item: WatchLevel):
    with database() as db:
        values = (item.symbol, item.price, item.direction)
        db.execute("""INSERT INTO watch_levels (symbol, price, direction, created_at) VALUES (?, ?, ?, ?)
                      ON CONFLICT(symbol, price, direction) DO NOTHING""", (*values, datetime.now(IST).isoformat()))
        return dict(db.execute("SELECT * FROM watch_levels WHERE symbol=? AND price=? AND direction=?", values).fetchone())


@router.delete("/levels/{level_id}", status_code=204, dependencies=[Depends(local_write)])
def remove_level(level_id: int):
    if not 0 < level_id <= 2**63-1:
        raise HTTPException(404, detail="Unknown watch level.")
    with database() as db:
        db.execute("DELETE FROM watch_levels WHERE id=?", (level_id,))
        db.execute("DELETE FROM watch_states WHERE watch_key=?", (f"manual:{level_id}",))
    return Response(status_code=204)


def process_scan(db, snapshot, ranked_all, prices):
    """Update alert state inside the scanner's transaction. Prices contain only verified, fresh bars."""
    end = parse_timestamp(snapshot["bar_end"])
    observed = parse_timestamp(snapshot["as_of"])
    if not timedelta(0) <= observed - end < BAR:
        return
    create_tables(db)
    end_text = end.isoformat()
    day = end.date().isoformat()
    db.execute("DELETE FROM watch_states WHERE watch_key LIKE 'scanner:%' AND substr(bar_end, 1, 10) < ?", (day,))
    existing = {key: (symbol, direction, boundary, active, parse_timestamp(previous))
                for key, symbol, direction, boundary, active, previous in db.execute("SELECT * FROM watch_states")}
    watches = []
    for level_id, symbol, level, direction, created in db.execute(
            "SELECT id, symbol, price, direction, created_at FROM watch_levels"):
        if symbol not in prices or parse_timestamp(created) > end:
            continue
        watches.append((f"manual:{level_id}", symbol, level, direction, level * MANUAL_TOLERANCE, "manual"))

    qualified = set()
    for row in ranked_all:
        symbol, direction = row["symbol"], row["direction"]
        if symbol not in prices:
            continue
        key = f"scanner:{day}:{symbol}:{direction}"
        qualified.add(key)
        width = (row["previous_high"] - row["previous_low"]) / 4
        watches.append((key, symbol, row["level"], direction, width, "scanner"))

    # Oscillating RSI or a single candle moving away must not retrigger an alert inside the zone.
    for key, (symbol, direction, boundary, active, previous) in existing.items():
        if key.startswith("scanner:") and key not in qualified and symbol in prices and previous < end:
            outside = prices[symbol] > boundary if direction == "support" else prices[symbol] < boundary
            if active and outside:
                db.execute("UPDATE watch_states SET active=0,bar_end=? WHERE watch_key=?", (end_text, key))

    for key, symbol, level, direction, width, origin in watches:
        price = prices[symbol]
        if not math.isfinite(price) or price <= 0:
            continue
        state = existing.get(key)
        if state and state[4] >= end:
            continue
        gap = price - level if direction == "support" else level - price
        # Crossing between two known consecutive closes counts. A stale or newly created
        # watch first seen far beyond the level cannot infer a crossing.
        latched = bool(state and state[3])
        crossed = state is not None and state[4] == end - BAR and not latched and gap < -width
        trigger = not latched and (origin == "scanner" or abs(gap) <= width or crossed)
        boundary = level + width if direction == "support" else level - width
        if trigger:
            db.execute("""INSERT OR IGNORE INTO watch_events
                (symbol,price,level,direction,origin,observed_at,bar_end,rule_version,watch_key)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                       (symbol, price, level, direction, origin, observed.isoformat(), end_text, VERSION, key))
        db.execute("""INSERT INTO watch_states VALUES (?,?,?,?,?,?)
                      ON CONFLICT(watch_key) DO UPDATE SET boundary=excluded.boundary,
                      active=excluded.active, bar_end=excluded.bar_end""",
                   (key, symbol, direction, boundary, int(gap <= width), end_text))
