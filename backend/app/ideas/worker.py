"""One ideas cycle: candidates -> evidence -> cache check -> engine -> hard rules -> ledger -> grading.

Reads the chart scan, cash candles, quarterly notices and ex-dates read-only. Writes only the ideas store.
AI requires both a configured opt-in and an engine supplied for this specific run.
"""

import argparse
import json
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable
from urllib.error import URLError
from urllib.request import Request, urlopen

from ..freshness import MIN_COVERAGE, scan_coverage, trading_day
from ..kite_capture_data import DATABASE as CANDLES, INTERVAL, continuous_close
from ..loader import IST, parse_timestamp
from ..session_cutoff import CollectionEnded, check_collection
from . import agent, candidates as picks, evidence as ev, fingerprint as fpr, ledger
from .tools import make_tools

BAN_URL = "https://nsearchives.nseindia.com/content/fo/fo_secban.csv"
BAN_SOURCE = "NSE F&O securities in ban period (fo_secban.csv)"
CANDLE_SOURCE = "Kite Connect v3 five-minute cash candles saved by the desk scanner"
DAILY_LOOKBACK = timedelta(days=120)
UPCOMING_SESSIONS = 5


def read_db(path):
    return closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5))


def session_bars(day):
    return (datetime.combine(day, continuous_close(day, cas_eligible=True), IST)
            - datetime.combine(day, datetime.min.time().replace(hour=9, minute=15), IST)) // INTERVAL


def candle_rows(symbols, start, end, cutoff, path=None):
    """Latest version of each bar known by the cutoff, per symbol."""
    path = path or CANDLES
    out = {s: {} for s in symbols}
    if not path.is_file() or not symbols:
        return {s: [] for s in symbols}
    marks = ",".join("?" * len(symbols))
    with read_db(path) as db:
        rows = db.execute(f"""SELECT symbol, bar_start, bar_end, open, high, low, close, volume, available_at
            FROM scan_candle_versions WHERE symbol IN ({marks}) AND bar_start >= ? AND bar_end <= ?
            AND available_at <= ? ORDER BY available_at""", (*symbols, start.isoformat(), end.isoformat(),
                                                             cutoff.isoformat()))
        for symbol, *row in rows:
            out[symbol][row[0]] = tuple(row)
    return {s: sorted(bars.values()) for s, bars in out.items()}


def local_daily_bars(symbols, day, cutoff):
    start = datetime.combine(day - DAILY_LOOKBACK, datetime.min.time(), IST)
    end = datetime.combine(day, datetime.min.time(), IST)
    rows = candle_rows(symbols, start, end, cutoff)
    return {s: ev.sessions_from_intraday(r, session_bars) for s, r in rows.items()}


def local_intraday(symbols, cutoff, observed):
    start = cutoff.replace(hour=9, minute=15, second=0, microsecond=0)
    rows = candle_rows(symbols, start, cutoff, observed)
    return {s: [{"bar_start": r[0], "bar_end": r[1], "open": r[2], "high": r[3], "low": r[4], "close": r[5],
                 "volume": r[6], "available_at": r[7]} for r in rr] for s, rr in rows.items()}


def read_notices(cutoff):
    from ..exchange_brief import database
    path = database()
    if not path.is_file():
        return []
    with read_db(path) as db:
        rows = db.execute("SELECT key, data FROM notices").fetchall()
    notices = [{**json.loads(data), "key": key} for key, data in rows]
    return [n for n in notices if parse_timestamp(n["available_at"]) <= cutoff]


def read_exdates(cutoff):
    if not CANDLES.is_file():
        return {}
    with read_db(CANDLES) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='context_exdates'").fetchone():
            return {}
        rows = db.execute("SELECT session_date, symbols FROM context_exdates WHERE observed_at <= ?",
                          (cutoff.isoformat(),)).fetchall()
    out = {}
    for day, symbols in rows:
        out.setdefault(day, set()).update(json.loads(symbols))
    return out


def fetch_ban_list(now):
    try:
        req = Request(BAN_URL, headers={"User-Agent": "TradeResearchDesk/1.0"})
        with urlopen(req, timeout=8) as response:
            text = response.read().decode("utf-8", "replace")
        return {"symbols": ev.parse_ban_list(text), "as_of": now.isoformat(), "source": BAN_URL}
    except (URLError, OSError, TimeoutError, UnicodeError):
        return None


def read_scan(now):
    from ..live_scanner import latest_scan
    from ..workspace_catalysts import review_scan
    scan = latest_scan(CANDLES, now)
    return review_scan(scan) if scan.get("as_of") else scan


def bars_for(symbol, since, as_of):
    end = min(since + timedelta(days=30), as_of)
    rows = candle_rows([symbol], since, end, as_of)[symbol]
    return [{"bar_start": r[0], "bar_end": r[1], "open": r[2], "high": r[3], "low": r[4], "close": r[5],
             "volume": r[6], "available_at": r[7]} for r in rows]


@dataclass
class Readers:
    scan: Callable = read_scan
    daily_bars: Callable = local_daily_bars
    intraday: Callable = local_intraday
    notices: Callable = read_notices
    exdates: Callable = read_exdates
    ban: Callable = fetch_ban_list
    bars_for: Callable = bars_for
    clock: Callable = time.monotonic
    wall: Callable = ledger.now_ist  # Times written to the store.
    deadline: datetime | None = None

    def check_time(self):
        if self.deadline:
            check_collection(self.deadline, self.wall())


def next_sessions(day, count):
    out, d = [], day
    while len(out) < count:
        d += timedelta(days=1)
        if trading_day(d) is not False:
            out.append(d.isoformat())
    return out


def run_cycle(now, *, engine=None, store=None, readers=None, recheck=()):
    readers = readers or Readers()
    now = now.astimezone(IST)
    with ledger.connect(store) as db:
        run_id = ledger.start_run(db, now)
    summary = {"status": "ok", "candidates": [], "excluded": [], "ai_calls": 0, "cache_skips": 0, "errors": [],
               "ideas": 0}
    cutoff = None
    try:
        scan = readers.scan(now)
        coverage = scan_coverage(scan)
        if not scan.get("bar_end"):
            summary["status"] = "no_scan"
        elif parse_timestamp(scan["bar_end"]).date() != now.date():
            summary["status"] = "no_scan_today"
        elif not coverage or coverage["done"] < MIN_COVERAGE * coverage["total"]:
            summary["status"] = "scanner_failed"
        else:
            cutoff = parse_timestamp(scan["bar_end"])
            cycle(now, cutoff, parse_timestamp(scan["as_of"]), scan, engine, store, readers, summary, set(recheck))
        readers.check_time()
        with ledger.connect(store) as db:
            graded = ledger.grade_due(db, readers.bars_for, now)
        summary["graded"] = graded
    except CollectionEnded:
        summary["status"] = "expired"
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError) as exc:
        summary["status"] = "error"
        summary["errors"].append(f"{type(exc).__name__}: {exc}")
    with ledger.connect(store) as db:
        ledger.finish_run(db, run_id, readers.wall(), status=summary["status"],
                          data_cutoff=cutoff.isoformat() if cutoff else None, candidates=len(summary["candidates"]),
                          ai_calls=summary["ai_calls"], cache_skips=summary["cache_skips"], errors=summary["errors"],
                          detail={"excluded": summary["excluded"], "ideas": summary["ideas"]})
    return summary


def cycle(now, cutoff, observed, scan, engine, store, readers, summary, recheck):
    """cutoff: the scan's last completed bar end. observed: the scan's as-of time, the availability limit."""
    day = cutoff.date()
    session = day.isoformat()
    relative = scan.get("relative_moves") or {}
    rows = {r["symbol"]: r for r in [*(scan.get("ranked") or []), *(relative.get("ranked") or []),
                                      *(relative.get("market_outliers") or [])]}
    notices = readers.notices(observed)
    published = {n["symbol"] for n in notices if n["status"] == "published"}
    symbols = sorted(set(rows) | (published & set(scan.get("coverage") or {})))
    daily_bars = readers.daily_bars(symbols, day, observed)
    intraday_bars = readers.intraday(symbols, cutoff, observed)
    daily, intraday = {}, {}
    with ledger.connect(store) as db:
        for s in symbols:
            daily[s], _ = ledger.static_daily(db, s, session,
                                              lambda s=s: ev.daily_features(daily_bars.get(s, []), day, ev.LOCAL_DAILY), now)
            intraday[s] = ev.intraday_features(intraday_bars.get(s, []), cutoff, daily[s], CANDLE_SOURCE, observed)
    found, excluded = picks.select(scan, daily=daily, intraday=intraday, daily_bars=daily_bars, notices=notices,
                                   cutoff=observed)
    summary["candidates"] = [{"symbol": c["symbol"], "setup": c["setup"]} for c in found]
    summary["excluded"] = excluded
    if not found:
        return
    readers.check_time()
    exdates, ban = readers.exdates(observed), readers.ban(now)
    upcoming_days = next_sessions(day, UPCOMING_SESSIONS)
    market = ev.market_context(scan)
    tools = make_tools(scan=scan, daily_bars=daily_bars, notices=notices, store=store, cutoff=cutoff)
    with ledger.connect(store) as db:
        enabled = ledger.ai_enabled(db) and engine is not None
        results = []
        for c in found:
            readers.check_time()
            s = c["symbol"]
            pack = ev.build_pack(c, cutoff=cutoff, daily=daily[s], intraday=intraday[s],
                                 results=ev.results_context(notices, s, observed), news=ev.news_context(rows.get(s)),
                                 events=ev.upcoming_events(notices, exdates, s, observed, upcoming_days),
                                 ban=ev.ban_status(ban, s), market=market,
                                 peers=ev.unknown(picks.NO_SECTOR, relative.get("benchmark_name")))
            previous = ledger.latest_analysis(db, s, session, c["setup"])
            fp = fpr.fingerprint(pack, playbook_version=agent.PLAYBOOK_VERSION,
                                 previous=(previous or {}).get("output"))
            ledger.save_evidence(db, pack, fp)
            run, reason = fpr.should_rerun(previous, fp, now, price=pack["today"]["last_price"]["value"],
                                           atr=pack["indicators"]["atr14_daily"]["value"], recheck=s in recheck)
            if not enabled:
                continue
            if not run:
                summary["cache_skips"] += 1
                continue
            # A model can take minutes. Release the write lock so the owner can switch AI off.
            db.commit()
            started = readers.wall()
            result = agent.analyse(pack, engine, tools, clock=readers.clock)
            summary["ai_calls"] += 1
            readers.check_time()
            verdict = None
            if result["status"] == "ok":
                verdict = {**agent.enforce(result["output"], pack, readers.wall()), "engine_output": result["output"]}
            stored = {**result, "output": verdict, "prompt_version": agent.PROMPT_VERSION,
                      "playbook_version": agent.PLAYBOOK_VERSION}
            # Store the fingerprint taken against this verdict's own zone, so unchanged inputs match next cycle.
            stored_fp = fpr.fingerprint(pack, playbook_version=agent.PLAYBOOK_VERSION, previous=verdict) if verdict else fp
            analysis_id = ledger.save_analysis(db, pack=pack, fp=stored_fp, engine=getattr(engine, "name", "engine"),
                                               started=started, finished=readers.wall(), result=stored)
            if verdict:
                results.append((analysis_id, verdict, pack, c))
            else:
                summary["errors"].append(f"{s}: {result['error']}")
        readers.check_time()
        recorded = {(r["symbol"], r["setup"]) for r in db.execute("SELECT symbol, setup FROM ideas WHERE session=?",
                                                                    (session,))}
        fresh = [r for r in results if (r[1]["symbol"], r[1]["setup"]) not in recorded]
        agent.cap_actionable([v for _, v, _, _ in fresh], ledger.actionable_today(db, session))
        for analysis_id, verdict, pack, c in fresh:
            if verdict["actionable"]:
                ledger.record_idea(db, analysis_id, verdict, pack, c["rule_direction"], readers.wall())
                summary["ideas"] += 1


def main():
    parser = argparse.ArgumentParser(description="Run one AI trade ideas cycle without an AI engine (code-only).")
    parser.add_argument("--once", action="store_true", required=True)
    parser.parse_args()
    print(json.dumps(run_cycle(datetime.now(IST)), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
