"""Collect the private NSE quarterly-results brief. Run with python -m backend.app.exchange_brief."""

import argparse
import csv
import hashlib
import json
import os
import sqlite3
from contextlib import closing
from datetime import date, datetime, time, timedelta
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from fastapi import APIRouter

from . import nse_earnings as nse
from .earnings_calendar import brief_window
from .loader import IST
from .session_cutoff import check_collection, collection_deadline, run_collection_cli
from .workspace_activity import worker_activity

BRIEF_DB = Path(__file__).resolve().parents[2] / "private-data" / "earnings" / "brief.sqlite3"
RULE_VERSION = "nse-quarterly-brief-v2"
BACKFILL_DAYS = 35
REPORT_FORMAT = 2
READ_ERRORS = (OSError, ValueError, TypeError, KeyError, ParseError, BadZipFile, OverflowError, EOFError, csv.Error, HTTPException)
router = APIRouter()


def database():
    return Path(os.getenv("TRADE_EARNINGS_DB", str(BRIEF_DB))).expanduser()


def now_ist():
    return datetime.now(IST)


def connect(path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600)
    except FileExistsError:
        path.chmod(0o600)
    else:
        os.close(fd)
    db = sqlite3.connect(path, timeout=30)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS reports (day TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS notices (key TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS runs (as_of TEXT PRIMARY KEY, data TEXT NOT NULL);
    """)
    return db


def base(as_of):
    start, end = brief_window(as_of.date())
    return dict(status="not_run", as_of=None, last_success_at=None, window_start=start.isoformat(),
                window_end=end.isoformat(), universe_count=None, universe_as_of=None, events=[], sources=[],
                rule_version=RULE_VERSION, message="The morning brief has not been collected yet.")


def latest(db, as_of):
    row = db.execute("SELECT data FROM runs WHERE as_of <= ? ORDER BY as_of DESC LIMIT 1", (as_of.isoformat(),)).fetchone()
    return json.loads(row[0]) if row else base(as_of)


def displayed_notices(records, eligible, start, end):
    # A reporting period, an explicit former meeting date, or the same event date
    # connects revisions. Merely sharing a company is insufficient.
    latest_by_symbol = {}
    priority = {"scheduled": 0, "rescheduled": 1, "cancelled": 2, "published": 3}

    def order(n):
        publication = n.get("published_at") or n.get("reported_on") or n["available_at"]
        return publication[:10], publication, priority[n["status"]], n["available_at"]

    for n in sorted(records, key=order):
        symbol, day, period = n["symbol"], n["event_date"], n.get("period")
        if symbol not in eligible:
            continue
        bucket = latest_by_symbol.setdefault(symbol, [])
        def same_period(other):
            # A source may state only the reporting month. Keep conflicting exact dates distinct.
            return bool(period and other and (period == other or (min(len(period), len(other)) == 7
                                                                  and period[:7] == other[:7])))

        matches = [i for i, old in enumerate(bucket) if same_period(old.get("period"))]
        if not matches:
            target = n.get("prior_date") or day
            matches = [i for i, old in enumerate(bucket) if old["event_date"] == target
                       and (not period or not old.get("period") or same_period(old["period"]))]
        if len(matches) == 1:
            index = matches[0]
            previous = bucket[index]
            if previous["status"] == "published" and n["status"] != "published":
                continue
            if previous["status"] == "cancelled" and not n["confirmed"]:
                continue
            periods = (period or "", previous.get("period") or "")
            bucket[index] = dict(n, period=max(periods, key=len) or None)
            if not n["confirmed"]:
                bucket[index].update(confirmed=True, quarter_source_url=previous.get("quarter_source_url", previous["source_url"]))
        elif n["confirmed"]:
            bucket.append(n)
    return sorted((n for bucket in latest_by_symbol.values() for n in bucket
                   if n["status"] != "cancelled" and start <= n["event_date"] <= end),
                  key=lambda n: (n["event_date"], n["symbol"], n.get("period") or ""))


def collect(path=None, clock=now_ist, fetch=nse.read_url):
    from .earnings_release_sources import locked

    path = Path(path) if path is not None else database()
    started = clock().astimezone(IST)
    deadline = collection_deadline(started)
    check_collection(deadline, started)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with locked(path.with_suffix(".brief.lock"), wait=False), worker_activity(path, "earnings", clock) as phase:
        phase("running", "Checking the exchange calendar and quarterly filings.")
        return _collect_started(path, clock, fetch, started, deadline)


def _collect_started(path, clock, fetch, started, deadline):
    snapshot = base(started)
    sources, fresh, report_updates = snapshot["sources"], [], {}
    uncertain, archived = set(), set()
    faults = []

    def get(url):
        check_collection(deadline, clock())
        try:
            return fetch(url)
        except HTTPError as exc:
            exc.close()
            raise

    def source(name, url, detail, ok=True):
        sources.append(dict(name=name, url=url, status="ok" if ok else "error",
                            observed_at=clock().astimezone(IST).isoformat(), detail=detail))
        if not ok:
            faults.append(name)

    eligible, names = set(), {}
    try:
        eligible, contract_day, url = nse.latest_contracts(started.date(), get)
        snapshot.update(universe_count=len(eligible), universe_as_of=contract_day.isoformat())
        source("NSE listed stock-option contracts", url, f"{len(eligible)} underlyings in the {contract_day} contract file.")
        expected = started.date()
        if started.time() < time(9, 15):
            expected -= timedelta(days=1)
        while expected.weekday() >= 5:
            expected -= timedelta(days=1)
        if contract_day < expected:
            faults.append("older contract file")
    except READ_ERRORS as exc:
        source("NSE listed stock-option contracts", nse.CONTRACT.format(started.date()), str(exc), False)
    try:
        names = nse.equity_names(get(nse.EQUITIES))
        missing = eligible - set(names.values())
        source("NSE listed equity names", nse.EQUITIES,
               f"Matched {len(eligible) - len(missing)} of {len(eligible)} eligible issuers.", not missing)
    except READ_ERRORS as exc:
        source("NSE listed equity names", nse.EQUITIES, str(exc), False)

    with closing(connect(path)) as db:
        saved = dict(db.execute("SELECT day, data FROM reports WHERE day >= ?",
                                ((started.date() - timedelta(days=BACKFILL_DAYS)).isoformat(),)))
        absent, errors = [], []
        last_day = started.date() - timedelta(days=1)
        newest_url = None
        for offset in reversed(range(BACKFILL_DAYS)):
            day = last_day - timedelta(days=offset)
            if day.weekday() >= 5:
                continue
            key, url = day.isoformat(), nse.REPORT.format(day)
            try:
                result = json.loads(saved.get(key, "{}"))
                if result.get("format") != REPORT_FORMAT:
                    blob = get(url)
                    seen = clock().astimezone(IST)
                    notices, pending = nse.report_meetings(blob, day, seen)
                    result = {"format": REPORT_FORMAT, "pending": pending}
                    fresh.extend(notices)
                    report_updates[key] = result
                uncertain.update(map(tuple, result["pending"]))
                archived.add(day)
                newest_url = url
            except HTTPError as exc:
                if exc.code != 404:
                    errors.append(f"{day} HTTP {exc.code}")
                    # Access restrictions or throttling apply to the whole source.
                    if exc.code in (401, 403, 429):
                        break
                else:
                    absent.append(str(day))
            except READ_ERRORS as exc:
                errors.append(f"{day} {exc}")
                if isinstance(exc, OSError):
                    break
        recency = f"Latest {max(archived)}." if archived else "No dated report available."
        detail = f"{len(archived)} daily reports in a {BACKFILL_DAYS}-calendar-day lookback. {recency}"
        if absent:
            detail += " No report posted for " + ", ".join(absent) + "."
        if errors:
            detail += " Read errors: " + ", ".join(errors[:2]) + "."
        expected_report = last_day
        while expected_report.weekday() >= 5:
            expected_report -= timedelta(days=1)
        archive_ok = not errors and expected_report in archived
        source(nse.ARCHIVE_SOURCE, newest_url or nse.REPORT.format(expected_report), detail, archive_ok)
        # Missing weekday reports may be exchange holidays, which this desk does not model.
        if absent:
            faults.append("one or more weekday report files absent")

        start, end = (date.fromisoformat(snapshot[key]) for key in ("window_start", "window_end"))
        url = nse.calendar_url(start, end)
        calendar = dict(status="unavailable", source_url=url, window_rows=None, eligible_rows=None, unresolved=[])
        try:
            if not eligible:
                raise ValueError("No dated stock-option roster available for comparison")
            total, matched, candidates = nse.calendar_meetings(get(url), eligible, start, end)
            calendar.update(status="checked", window_rows=total, eligible_rows=matched, unresolved=candidates)
            source("NSE equity event calendar", url, f"{total} meetings in the date window. {matched} matched the options roster.")
        except READ_ERRORS as exc:
            source("NSE equity event calendar", url, str(exc), False)
        calendar["observed_at"] = sources[-1]["observed_at"]
        snapshot["calendar_check"] = calendar

        for name in nse.FEEDS:
            url, skipped = nse.feed_url(name), 0
            try:
                items = nse.feed_items(get(url), name, clock().astimezone(IST))
                for item in items:
                    try:
                        if not names.get(nse.company_key(item["title"])):
                            relevant = name != "NSE announcements" or nse.FINANCIAL.search(item["description"])
                            if relevant and nse.exchange_time(item["pubDate"]).date() >= started.date():
                                skipped += 1
                            continue
                        entry = nse.rss_notice(item, name, names, eligible, clock().astimezone(IST), get)
                        if entry:
                            entry["available_at"] = clock().astimezone(IST).isoformat()
                            fresh.append(entry)
                    except READ_ERRORS:
                        skipped += 1
                detail = f"{len(items)} RSS entries received."
                if skipped:
                    detail += f" {skipped} entries could not be matched to an issuer or confirmed."
                source(name, url, detail, not skipped)
            except READ_ERRORS as exc:
                source(name, url, str(exc), False)

        # Atomically persist both a report's normalized observations and its processed marker.
        with db:
            db.execute("BEGIN IMMEDIATE")
            finished = clock().astimezone(IST)
            check_collection(deadline, finished)
            if finished.date() != started.date():
                raise ValueError("Collection crossed midnight in India; run again for the new window")
            existing = db.execute("SELECT data FROM runs WHERE as_of = ?", (finished.isoformat(),)).fetchone()
            if existing:
                return json.loads(existing[0])
            for day, result in report_updates.items():
                db.execute("INSERT INTO reports VALUES (?, ?) ON CONFLICT(day) DO UPDATE SET data=excluded.data",
                           (day, json.dumps(result)))
            for entry in fresh:
                identity = {k: v for k, v in entry.items() if k != "available_at"}
                key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
                db.execute("INSERT OR IGNORE INTO notices VALUES (?, ?)", (key, json.dumps(entry)))
            known = (json.loads(row[0]) for row in db.execute("SELECT data FROM notices"))
            events = displayed_notices((n for n in known if n["available_at"] <= finished.isoformat()
                                        and (n["published_at"] or "") <= finished.isoformat()), eligible,
                                       snapshot["window_start"], snapshot["window_end"])
            known_pairs = {(n["symbol"], n["event_date"]) for n in events}
            # The calendar is a current snapshot. Keep unmatched purposes visible for
            # review without manufacturing an original filing or backdating a notice.
            calendar["unresolved"] = [row for row in calendar["unresolved"]
                                      if (row["symbol"], row["event_date"]) not in known_pairs]
            if calendar["unresolved"]:
                faults.append("calendar meetings awaiting filing verification")
            remaining = sorted((s, d) for s, d in uncertain - known_pairs
                               if s in eligible and snapshot["window_start"] <= d <= snapshot["window_end"])
            if remaining:
                faults.append("unconfirmed reporting periods")
            retrieved = sum(s["name"] in nse.FEEDS and s["status"] == "ok" for s in sources)
            prior = latest(db, finished)
            effective = bool(eligible and (archived or retrieved and names or calendar["status"] == "checked"))
            status = "unavailable" if not effective else "partial" if faults else "ready"
            message = f"Checked {len(archived)} dated NSE reports. {retrieved} of {len(nse.FEEDS)} rolling feeds passed all checks. "
            if eligible:
                message += f"Found {len(events)} confirmed quarterly events among {len(eligible)} eligible stocks in this window."
            else:
                message += "Current stock-option eligibility could not be established."
            if remaining:
                message += f" Quarterly period unconfirmed for {', '.join(s for s, _ in remaining)}."
            if faults:
                message += " Coverage incomplete: " + ", ".join(dict.fromkeys(faults)) + "."
            last_complete = prior["last_success_at"] if prior["rule_version"] == RULE_VERSION else None
            snapshot.update(as_of=finished.isoformat(), events=events, status=status, message=message,
                            last_success_at=finished.isoformat() if status == "ready" else last_complete)
            db.execute("INSERT INTO runs VALUES (?, ?)", (finished.isoformat(), json.dumps(snapshot)))
    return snapshot


def read_brief(path=None, now=None):
    now = (now or now_ist()).astimezone(IST)
    path = Path(path) if path is not None else database()
    if not path.is_file():
        return base(now)
    try:
        with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=5)) as db:
            result = latest(db, now)
    except sqlite3.Error:
        return dict(base(now), status="unavailable", message="The saved morning brief could not be read.")
    if result["as_of"] and result["window_start"] != now.date().isoformat():
        result.update(status="stale", message="Showing the last collected window. " + result["message"])
    return result


@router.get("/api/workspace/earnings")
def workspace_earnings():
    from .freshness import brief_freshness

    now = now_ist()
    brief = read_brief(now=now)
    return {**brief, "freshness": brief_freshness(brief, now)}


def collect_and_report():
    result = collect()
    print(json.dumps(result, indent=2))
    return int(result["status"] == "unavailable")


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    return run_collection_cli(collect_and_report)


if __name__ == "__main__":
    raise SystemExit(main())
