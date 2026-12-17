"""Read-only desk activity. Worker phases and published research have separate clocks."""

import json
import logging
import os
import sqlite3
from contextlib import closing, contextmanager, suppress
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from fastapi import APIRouter

from .kite_capture_data import DATABASE, INTERVAL, continuous_close
from .loader import IST, parse_timestamp
from .session_cutoff import CollectionEnded, collection_deadline

router = APIRouter(prefix="/api/workspace")
LOG = logging.getLogger(__name__)
try:
    import fcntl
except ImportError:  # Published snapshots can also be read on non-POSIX hosts.
    fcntl = None


def marker_dir(store, job):
    return store.with_name(store.name + ".activity") / job


def read_marker(path):
    # A locked inode belongs to a live worker. A killed worker releases its lock
    # in the kernel, including at the hard cutoff. No PID lookup or heartbeat.
    with path.open() as f:
        item = json.load(f)
        try:
            fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
            live = False
        except BlockingIOError:
            live = True
        if not os.path.samestat(os.fstat(f.fileno()), path.stat()):
            return None  # This phase changed while it was being read.
    return item, live


@contextmanager
def worker_activity(store, job, clock):
    """Publish only phase transitions; concurrent collectors own separate markers."""
    directory = marker_dir(store, job)
    path = directory / (uuid4().hex + ".json")
    held = None
    started = None
    # A stopped/crashed worker keeps its last phase for inspection until the
    # next invocation. Never remove an active concurrent worker's marker.
    if fcntl is not None:
        with suppress(OSError):
            for prior in directory.glob("*.json"):
                try:
                    record = read_marker(prior)
                except (OSError, ValueError):
                    continue
                if record and not record[1]:
                    prior.unlink(missing_ok=True)

    def phase(state, message, next_at=None):
        nonlocal held, started
        if fcntl is None:
            return
        at = clock().astimezone(IST)
        if state == "running" or started is None:
            started = at
        item = dict(state=state, message=message, started_at=started.isoformat(),
                    updated_at=at.isoformat(), next_at=next_at.isoformat() if next_at else None)
        # Lock the new immutable document before exposing it by atomic rename.
        # The old document stays readable even during the write.
        temp = None
        try:
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            temp = NamedTemporaryFile(mode="w", dir=directory, delete=False)
            fcntl.flock(temp, fcntl.LOCK_EX)
            json.dump(item, temp)
            temp.flush()
            os.replace(temp.name, path)
            if held is not None:
                with suppress(OSError):
                    held.close()
            held, temp = temp, None
        except OSError as exc:
            LOG.warning("Could not publish worker activity (%s)", type(exc).__name__)
        finally:
            if temp is not None:
                with suppress(OSError):
                    temp.close()
                with suppress(OSError):
                    Path(temp.name).unlink(missing_ok=True)

    try:
        yield phase
    except (KeyboardInterrupt, CollectionEnded):
        phase("interrupted", "Collection stopped before the current work finished.")
        raise
    except Exception:
        phase("error", "The worker stopped with an error.")
        raise
    else:
        with suppress(OSError):
            path.unlink(missing_ok=True)
    finally:
        if held is not None:
            with suppress(OSError):
                held.close()


def saved_result(store, job, now):
    if not store.is_file():
        return None
    table = "workspace_scans" if job == "charts" else "runs"
    # Both tables have a primary key on as_of. Read the latest committed row's
    # metadata without fetching chart series, rankings or the notice ledger.
    with closing(sqlite3.connect(store.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
            return None
        cutoff = (now.isoformat(timespec="microseconds"),)
        if job == "earnings":
            return db.execute("""SELECT as_of,json_extract(data,'$.window_start'),json_extract(data,'$.status')
                FROM runs WHERE as_of <= ? ORDER BY as_of DESC LIMIT 1""", cutoff).fetchone()

        from .live_scanner import RULE

        # Match the production desk's bar and corrected-rule preference, including
        # legacy auction rows. No earlier receipt can contain a later bar once
        # we reach the selected bar close, so only recent indexed rows are read.
        best_key, best = None, None
        rows = db.execute("""SELECT as_of,bar_end,json_extract(payload,'$.state'),json_extract(payload,'$.rule_version')
            FROM workspace_scans WHERE as_of <= ? ORDER BY as_of DESC""", cutoff)
        for stamp, bar, coverage, rule in rows:
            received = parse_timestamp(stamp)
            if best_key and received < best_key[0]:
                break
            end = parse_timestamp(bar)
            close = continuous_close(end.date(), cas_eligible=True)
            key = (end, rule == RULE, received)
            if close and end <= received and end.time() <= close and (best_key is None or key > best_key):
                best_key, best = key, (stamp, bar, coverage)
        return best


def job_status(store, job, now):
    label = "Chart scan" if job == "charts" else "Quarterly brief"
    result = dict(state="unknown", message=f"{label} has no recorded activity yet.", started_at=None,
                  last_published_at=None, next_at=None)
    row = None
    try:
        from .session_scanner import current
        display = current(store.with_suffix(".session.sock")) if job == "charts" else None
        if display is None:
            row = saved_result(store, job, now)
        else:
            result.update(session_only=True, message="Waiting for the first session-only scan.")
            scan = display["scan"]
            if scan and parse_timestamp(scan["as_of"]) <= now:
                row = scan["as_of"], scan["bar_end"], scan["state"]
        if row:
            stamp, reference, coverage = row
            published = parse_timestamp(stamp)
            if published > now:
                raise ValueError("Future publication")
            result["last_published_at"] = stamp
            if job == "charts" and display is None:
                from .live_scanner import read_row

                review = read_row(store, "manual_chart_review", """
                    SELECT finished_at FROM manual_chart_review WHERE source_as_of=? AND finished_at<=?""",
                    (stamp, now.isoformat(timespec="microseconds")))
                if review:
                    result["review_of"] = stamp
                    result["last_published_at"] = review[0]
            stale = (now >= parse_timestamp(reference) + INTERVAL if job == "charts"
                     else reference != now.date().isoformat())
            if stale:
                result.update(state="stale", message=f"The latest {label.lower()} is out of date.")
            elif coverage == "unavailable":
                result.update(state="error", message="The quarterly brief could not verify source coverage.")
            elif coverage == "partial":
                result.update(state="partial", message=f"{label} published with partial coverage.")
            elif coverage in ("current", "ready"):
                result.update(state="complete", message=f"{label} complete.")
            else:
                result.update(state="unknown", message=f"{label} published with unknown coverage.")
    except (OSError, sqlite3.Error, TypeError, ValueError):
        result.update(state="error", message=f"The saved {label.lower()} status could not be read.")

    return resolve_activity(store, job, now, label, result)


def resolve_activity(store, job, now, label, result):
    """Overlay observed worker phases on the most recent saved result."""
    active, stopped = [], []
    try:
        for path in marker_dir(store, job).glob("*.json") if fcntl else ():
            try:
                record = read_marker(path)
            except FileNotFoundError:
                continue
            if record is None:
                continue
            item, live = record
            at = parse_timestamp(item["updated_at"])
            if at > now or at.date() != now.date():
                continue
            if not live or now >= collection_deadline(now):
                if item["state"] == "between":
                    continue
                if item["state"] != "error":
                    item.update(state="interrupted", message=f"The {label.lower()} stopped before completion.")
                item["next_at"] = None
                latest = result["last_published_at"] or result.get("source_as_of")
                if not latest or at >= parse_timestamp(latest):
                    stopped.append((at, item))
            else:
                active.append((at, item))
    except (OSError, ValueError, KeyError, TypeError):
        result.update(state="unknown", message=f"The current {label.lower()} phase could not be read.")
        return result
    if active or stopped:
        _, item = max(active or stopped, key=lambda pair: pair[0])
        if item["state"] != "between":
            result.update(state=item["state"], message=item["message"], started_at=item["started_at"])
        planned = item["next_at"]
        result["next_at"] = planned if planned and parse_timestamp(planned) > now else None
    elif job == "charts" and fcntl and now < collection_deadline(now) and legacy_collector_running(store):
        result["message"] = ("Market-data collector active. Latest chart scan published; current phase unreported."
                             if result["last_published_at"] and parse_timestamp(result["last_published_at"]).date() == now.date()
                             else "Market-data collector active. Waiting for today's first published chart scan.")
        if result["state"] in {"unknown", "stale"}:
            result["state"] = "unknown"
    return result


def legacy_collector_running(store):
    # The original collector predates phase reports. Never create its lock file
    # or infer whether it has completed sign-in from an active lock.
    try:
        with store.with_suffix(".collector.lock").open("rb") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
        return False
    except OSError:
        return False


def research_status(store, job, now):
    from .catalyst_sources import latest_checks
    from .paper_trial import VERSION

    label = "News & filings" if job == "news" else "Paper tests"
    result = dict(state="unknown", message=f"{label} has no saved check yet.", started_at=None,
                  last_published_at=None, next_at=None, source_as_of=None)
    table = "catalyst_checks" if job == "news" else "protocols"
    try:
        if store.is_file():
            with closing(sqlite3.connect(store.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
                exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
                if exists and job == "news":
                    checks = list(latest_checks(db, now).values())
                    checked = [row["checked_at"] for row in checks if row["checked_at"]]
                    if checked:
                        states = {row["status"] for row in checks}
                        if states == {"ok"}:
                            state, detail = "complete", "The configured news sources passed their last checks."
                        elif parse_timestamp(max(checked)).date() != now.date() or states == {"stale"}:
                            state, detail = "stale", "The latest saved news checks are out of date."
                        elif states.isdisjoint({"ok", "partial"}):
                            state, detail = "error", "Current news source coverage could not be verified."
                        else:
                            state, detail = "partial", "The latest news checks have incomplete coverage."
                        result.update(state=state, message=detail, source_as_of=max(checked))
                elif exists:
                    row = db.execute("SELECT as_of FROM protocols WHERE version=? AND as_of<=?",
                                     (VERSION, now.isoformat(timespec="microseconds"))).fetchone()
                    if row and row[0]:
                        as_of = parse_timestamp(row[0])
                        state = "stale" if as_of.date() != now.date() else "complete"
                        result.update(state=state, source_as_of=row[0],
                                      message="The ledger records the last evaluation. Open 30-minute outcomes can still be pending.")
    except (OSError, sqlite3.Error, TypeError, ValueError, KeyError):
        result.update(state="error", message=f"The saved {label.lower()} status could not be read.")
    return resolve_activity(store, job, now, label, result)


@router.get("/activity")
def workspace_activity():
    from .brief_schedule import schedule_status
    from .exchange_brief import database
    from .ideas.routes import activity_status as ideas_status
    from .paper_trial import LEDGER

    now = datetime.now(IST)
    earnings = database()
    brief = job_status(earnings, "earnings", now)
    news = research_status(earnings, "news", now)
    alarm = schedule_status(now)
    if alarm["state"] == "scheduled":
        brief["next_at"] = alarm["scheduled_at"]
        # A live scanner can have an earlier news review than the optional alarm.
        if alarm["include_news"] and (not news["next_at"] or
                                      parse_timestamp(alarm["scheduled_at"]) < parse_timestamp(news["next_at"])):
            news["next_at"] = alarm["scheduled_at"]
    return dict(as_of=now.isoformat(), jobs={
        "charts": job_status(DATABASE, "charts", now),
        "earnings": brief,
        "news": news,
        "paper": research_status(LEDGER, "paper", now),
        "ideas": ideas_status(now),
    })
