"""The ideas store (plan section 6) and grading (section 7).

Only this module writes private-data/ideas/ideas.sqlite3. Ideas are immutable once written, and an
idea is written before its entry window opens: grading only counts bars that start after it was recorded.
"""

import json
import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta
from math import isfinite
from pathlib import Path
from statistics import mean

from ..freshness import OPEN, session_close, trading_day
from ..kite_capture_data import INTERVAL
from ..loader import IST, parse_timestamp

STORE = Path(__file__).resolve().parents[3] / "private-data" / "ideas" / "ideas.sqlite3"
GRADING_VERSION = "ideas-grading-v2"
COSTS = (0.05, 0.10)  # Round-trip cost scenarios, percent.
MIN_GRADED = 30

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS static_daily (symbol TEXT NOT NULL, session TEXT NOT NULL, computed_at TEXT NOT NULL,
    features TEXT NOT NULL, PRIMARY KEY (symbol, session)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS evidence (symbol TEXT NOT NULL, data_cutoff TEXT NOT NULL, fingerprint TEXT NOT NULL,
    pack TEXT NOT NULL, sources TEXT NOT NULL, PRIMARY KEY (symbol, data_cutoff, fingerprint)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS analyses (id INTEGER PRIMARY KEY, symbol TEXT NOT NULL, session TEXT NOT NULL,
    setup TEXT NOT NULL, rule_direction TEXT NOT NULL, time_stop_sessions INTEGER NOT NULL,
    fingerprint TEXT NOT NULL, engine TEXT NOT NULL, prompt_version TEXT NOT NULL,
    playbook_version TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT NOT NULL, data_cutoff TEXT NOT NULL,
    status TEXT NOT NULL, output TEXT, tool_calls TEXT NOT NULL, error TEXT);
CREATE INDEX IF NOT EXISTS analyses_by_stock ON analyses (symbol, session, setup, finished_at);
CREATE TABLE IF NOT EXISTS ideas (id INTEGER PRIMARY KEY, analysis_id INTEGER NOT NULL UNIQUE REFERENCES analyses(id),
    symbol TEXT NOT NULL, session TEXT NOT NULL, setup TEXT NOT NULL, direction TEXT NOT NULL,
    rule_direction TEXT NOT NULL, recorded_at TEXT NOT NULL, data_cutoff TEXT NOT NULL, idea TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS ideas_immutable_update BEFORE UPDATE ON ideas
    BEGIN SELECT RAISE(ABORT, 'ideas are immutable'); END;
CREATE TRIGGER IF NOT EXISTS ideas_immutable_delete BEFORE DELETE ON ideas
    BEGIN SELECT RAISE(ABORT, 'ideas are immutable'); END;
CREATE TABLE IF NOT EXISTS outcomes (idea_id INTEGER PRIMARY KEY REFERENCES ideas(id), graded_at TEXT NOT NULL,
    grading_version TEXT NOT NULL, outcome TEXT NOT NULL);
-- Section 7 comparisons on the same candidates: the AI verdict (no trade = 0), the rule direction, its opposite.
CREATE TABLE IF NOT EXISTS comparisons (analysis_id INTEGER PRIMARY KEY REFERENCES analyses(id),
    graded_at TEXT NOT NULL, grading_version TEXT NOT NULL, ai TEXT NOT NULL, rule TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, finished_at TEXT, status TEXT NOT NULL,
    data_cutoff TEXT, candidates INTEGER NOT NULL DEFAULT 0, ai_calls INTEGER NOT NULL DEFAULT 0,
    cache_skips INTEGER NOT NULL DEFAULT 0, errors TEXT NOT NULL DEFAULT '[]', detail TEXT NOT NULL DEFAULT '{}');
"""


def iso(value):
    return value.astimezone(IST).isoformat()


@contextmanager
def connect(path=None):
    path = Path(path or STORE)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.close(os.open(path, os.O_RDWR | os.O_CREAT, 0o600))
    with closing(sqlite3.connect(path, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA)
        with db:
            yield db


@contextmanager
def read_only(path=None):
    """Readers never create the store. A missing store reads as empty."""
    path = Path(path or STORE)
    if not path.is_file():
        yield None
        return
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        yield db


# Settings. Background AI use is off until the owner turns it on (project brief consent rule).

def setting(db, key, default=None):
    row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone() if db else None
    return row["value"] if row else default


def set_setting(db, key, value, now):
    db.execute("INSERT INTO settings VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,"
               " updated_at=excluded.updated_at", (key, value, iso(now)))


def ai_enabled(db):
    return setting(db, "ai_enabled") == "true"


def set_ai_enabled(db, enabled, now):
    set_setting(db, "ai_enabled", "true" if enabled else "false", now)


def engine_choice(db):
    """The owner's chosen engine and model; an empty model means the engine's own default."""
    return setting(db, "engine", "claude-code"), setting(db, "model", "") or None


# Daily static inputs: computed once per stock per session.

def static_daily(db, symbol, session, compute, now):
    row = db.execute("SELECT features FROM static_daily WHERE symbol=? AND session=?", (symbol, session)).fetchone()
    if row:
        return json.loads(row["features"]), True
    features = compute()
    db.execute("INSERT INTO static_daily VALUES (?,?,?,?)", (symbol, session, iso(now), json.dumps(features)))
    return features, False


def save_evidence(db, pack, fp):
    db.execute("INSERT OR IGNORE INTO evidence VALUES (?,?,?,?,?)",
               (pack["symbol"], pack["data_cutoff"], fp, json.dumps(pack), json.dumps(pack["inputs"])))


def latest_analysis(db, symbol, session, setup):
    row = db.execute("""SELECT * FROM analyses WHERE symbol=? AND session=? AND setup=?
                        ORDER BY finished_at DESC, id DESC LIMIT 1""", (symbol, session, setup)).fetchone()
    return None if row is None else {**dict(row), "output": json.loads(row["output"]) if row["output"] else None}


def save_analysis(db, *, pack, fp, engine, started, finished, result):
    cursor = db.execute("""INSERT INTO analyses (symbol, session, setup, rule_direction, time_stop_sessions,
        fingerprint, engine, prompt_version, playbook_version, started_at, finished_at, data_cutoff, status, output,
        tool_calls, error) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (pack["symbol"], pack["data_cutoff"][:10], pack["setup"], pack["rule_direction"], pack["time_stop_sessions"],
         fp, engine, result["prompt_version"],
         result["playbook_version"], iso(started), iso(finished), pack["data_cutoff"], result["status"],
         json.dumps(result["output"]) if result["output"] is not None else None,
         json.dumps(result["tool_calls"]), result["error"]))
    return cursor.lastrowid


def actionable_today(db, session):
    return db.execute("SELECT count(*) FROM ideas WHERE session=?", (session,)).fetchone()[0]


def record_idea(db, analysis_id, verdict, pack, rule_direction, recorded_at):
    """Write an actionable idea. recorded_at must be at or after its data cutoff; entries count only after it."""
    if parse_timestamp(pack["data_cutoff"]) > recorded_at:
        raise ValueError("An idea cannot be recorded before its data cutoff.")
    db.execute("""INSERT INTO ideas (analysis_id, symbol, session, setup, direction, rule_direction, recorded_at,
        data_cutoff, idea) VALUES (?,?,?,?,?,?,?,?,?)""",
        (analysis_id, pack["symbol"], pack["data_cutoff"][:10], pack["setup"], verdict["verdict"], rule_direction,
         iso(recorded_at), pack["data_cutoff"], json.dumps(verdict)))


def start_run(db, started):
    return db.execute("INSERT INTO runs (started_at, status) VALUES (?, 'running')", (iso(started),)).lastrowid


def finish_run(db, run_id, finished, *, status, data_cutoff=None, candidates=0, ai_calls=0, cache_skips=0,
               errors=(), detail=None):
    db.execute("""UPDATE runs SET finished_at=?, status=?, data_cutoff=?, candidates=?, ai_calls=?, cache_skips=?,
        errors=?, detail=? WHERE id=?""", (iso(finished), status, data_cutoff, candidates, ai_calls,
        cache_skips, json.dumps(list(errors)), json.dumps(detail or {}), run_id))


# Grading (section 7). Missing observations must never turn a missed session into a longer hold.

def _visible_bars(bars, recorded_at, as_of):
    """Keep the latest visible revision. Simultaneous conflicts leave a gap."""
    known = {}
    for bar in bars:
        start = parse_timestamp(bar["bar_start"])
        if start < recorded_at or start + INTERVAL > as_of or not bar.get("available_at"):
            continue
        end, seen = parse_timestamp(bar["bar_end"]), parse_timestamp(bar["available_at"])
        if end != start + INTERVAL or not end <= seen <= as_of:
            continue
        previous = known.get(start)
        if previous is None or seen > previous[0]:
            known[start] = seen, bar
        elif seen == previous[0] and previous[1] != bar:
            known[start] = seen, None
    return {start: bar for start, (_, bar) in known.items()}


def _valid_bar(bar):
    return (bar is not None and type(bar.get("volume")) is int and bar["volume"] > 0
            and all(type(bar.get(k)) in (int, float) and isfinite(bar[k]) and bar[k] > 0
                    for k in ("open", "high", "low", "close"))
            and bar["low"] <= bar["open"] <= bar["high"] and bar["low"] <= bar["close"] <= bar["high"])


def _window(bars, recorded_at, sessions, as_of):
    """Return the consecutive, observable prefix and whether the configured close was reached."""
    if recorded_at.utcoffset() is None or as_of.utcoffset() is None:
        raise ValueError("Idea grading needs offset-aware timestamps.")
    if type(sessions) is not int or not 1 <= sessions <= 10:
        raise ValueError("Expected a time stop of 1 to 10 sessions.")
    recorded_at, as_of = recorded_at.astimezone(IST), as_of.astimezone(IST)
    known = _visible_bars(bars, recorded_at, as_of)
    window = []
    for offset in range((as_of.date() - recorded_at.date()).days + 1):
        day = recorded_at.date() + timedelta(days=offset)
        trading = trading_day(day)
        if trading is None:
            break
        if not trading:
            continue
        start = datetime.combine(day, OPEN, IST)
        close = datetime.combine(day, session_close(day), IST)
        while start < recorded_at and start < close:
            start += INTERVAL
        if start >= close:
            continue
        while start < close:
            bar = known.get(start)
            if not _valid_bar(bar):
                return window, False
            window.append(bar)
            start += INTERVAL
        sessions -= 1
        if not sessions:
            return window, True
    return window, False


def net(gross, *, filled=True):
    return {f"net_{int(c * 100)}bp_pct": gross - c if filled else 0.0 for c in COSTS}


def grade(idea, bars, recorded_at, *, as_of):
    """Fill in the entry zone before the time stop; exit at stop, first target or the time-stop close.

    Stops take priority, including adverse opening gaps on positions already held.
    Timestamps refer to the completed bars. Returns None while the idea is open.
    """
    window, complete = _window(bars, recorded_at, idea["time_stop_sessions"], as_of)
    long = idea["verdict"] == "long"
    low, high = sorted(idea["entry"]["zone"])
    stop, target = idea["stop"], idea["targets"][0]
    entry = None
    for bar in window:
        entering = entry is None
        if entering:
            if bar["low"] > high or bar["high"] < low:
                continue
            entry = min(high, max(low, bar["open"]))
            filled_at = bar["bar_end"]
        hit_stop = bar["low"] <= stop if long else bar["high"] >= stop
        if hit_stop:
            exit_price = stop
            if not entering:
                exit_price = min(stop, bar["open"]) if long else max(stop, bar["open"])
            return outcome(idea, entry, exit_price, "stop", bar["bar_end"], filled_at)
        # Opening on the target side of the zone means the extreme may precede
        # entry. Only a close at or through the target confirms a later touch.
        if entering and (bar["open"] > high if long else bar["open"] < low):
            hit_target = bar["close"] >= target if long else bar["close"] <= target
        else:
            hit_target = bar["high"] >= target if long else bar["low"] <= target
        if hit_target:
            return outcome(idea, entry, target, "target", bar["bar_end"], filled_at)
    if not complete:
        return None
    if entry is None:
        return {"filled": False, "exit_reason": "not_filled", "r_multiple": None, "gross_pct": 0.0, **net(0.0, filled=False),
                "entry_price": None, "exit_price": None, "filled_at": None, "exit_at": None}
    return outcome(idea, entry, window[-1]["close"], "time", window[-1]["bar_end"], filled_at)


def outcome(idea, entry, exit_price, reason, exit_at, filled_at):
    sign = 1 if idea["verdict"] == "long" else -1
    gross = sign * 100 * (exit_price - entry) / entry
    risk = abs(entry - idea["stop"])
    return {"filled": True, "exit_reason": reason, "entry_price": entry, "exit_price": exit_price,
            "r_multiple": sign * (exit_price - entry) / risk if risk else None, "gross_pct": gross, **net(gross),
            "filled_at": filled_at, "exit_at": exit_at}


def baseline(direction, bars, recorded_at, sessions, *, as_of):
    """Rule-only comparison: enter at the first bar's open after recording, exit at the time-stop close."""
    window, complete = _window(bars, recorded_at, sessions, as_of)
    if not complete:
        return None
    sign = 1 if direction == "long" else -1
    gross = sign * 100 * (window[-1]["close"] - window[0]["open"]) / window[0]["open"]
    return {"gross_pct": gross, **net(gross)}


def save_outcome(db, idea_id, result, now):
    db.execute("INSERT OR IGNORE INTO outcomes VALUES (?,?,?,?)", (idea_id, iso(now), GRADING_VERSION, json.dumps(result)))


def save_comparison(db, analysis_id, ai, rule, now):
    db.execute("INSERT OR IGNORE INTO comparisons VALUES (?,?,?,?,?)",
               (analysis_id, iso(now), GRADING_VERSION, json.dumps(ai), json.dumps(rule)))


NO_TRADE = {"filled": False, "exit_reason": "no_trade", "r_multiple": None, "gross_pct": 0.0, **net(0.0, filled=False)}


def scorecard(graded, compare):
    """graded: closed idea outcomes. compare: [{"ai", "rule"}] for every analysed candidate with a closed window."""
    filled = [g for g in graded if g["filled"]]
    rs = [o["r_multiple"] for o in filled if o["r_multiple"] is not None]
    avg = lambda values: mean(values) if values else None
    card = {
        "ideas": len(graded), "filled": len(filled),
        "fill_rate": len(filled) / len(graded) if graded else None,
        "win_rate": sum(r > 0 for r in rs) / len(rs) if rs else None,
        "average_r": avg(rs), "expectancy_r": avg(rs),
        "expectancy_net_5bp_pct": avg([g["net_5bp_pct"] for g in graded]),
        "expectancy_net_10bp_pct": avg([g["net_10bp_pct"] for g in graded]),
        "comparison": {
            "count": len(compare),
            "ai_net_5bp_pct": avg([g["ai"]["net_5bp_pct"] for g in compare]),
            "rule_net_5bp_pct": avg([g["rule"]["net_5bp_pct"] for g in compare]),
            "opposite_net_5bp_pct": avg([-g["rule"]["gross_pct"] - COSTS[0] for g in compare]),
            "no_trade_pct": 0.0 if compare else None,
        },
        "grading_version": GRADING_VERSION,
        "warning": "Too few graded ideas to judge" if len(graded) < MIN_GRADED else None,
    }
    return card


def grade_due(db, bars_for, now):
    """Grade closed windows. One comparison per stock, setup and session: the idea if one was recorded,
    otherwise the day's latest successful analysis counts as no trade. Open windows stay ungraded."""
    rows = db.execute("""SELECT a.*, i.id AS idea_id, i.recorded_at, i.idea FROM analyses a
        LEFT JOIN ideas i ON i.analysis_id = a.id
        WHERE a.status='ok' AND a.id NOT IN (SELECT analysis_id FROM comparisons)
        ORDER BY a.symbol, a.session, a.setup, (i.id IS NOT NULL) DESC, a.finished_at DESC, a.id DESC""").fetchall()
    chosen, graded = {}, 0
    for row in rows:
        if parse_timestamp(row["finished_at"]) > now or (row["recorded_at"] and parse_timestamp(row["recorded_at"]) > now):
            continue
        chosen.setdefault((row["symbol"], row["session"], row["setup"]), row)
    for row in chosen.values():
        done = db.execute("""SELECT 1 FROM comparisons c JOIN analyses a ON a.id=c.analysis_id
            WHERE a.symbol=? AND a.session=? AND a.setup=?""", (row["symbol"], row["session"], row["setup"])).fetchone()
        if done:
            continue
        start = parse_timestamp(row["recorded_at"] or row["finished_at"])
        bars = bars_for(row["symbol"], start, now)
        rule = baseline(row["rule_direction"], bars, start, row["time_stop_sessions"], as_of=now)
        if rule is None:
            continue
        if row["idea_id"] is not None:
            ai = grade(json.loads(row["idea"]), bars, start, as_of=now)
            if ai is None:
                continue
            save_outcome(db, row["idea_id"], ai, now)
        else:
            ai = NO_TRADE
        save_comparison(db, row["id"], ai, rule, now)
        graded += 1
    return graded


def now_ist():
    return datetime.now(IST)
