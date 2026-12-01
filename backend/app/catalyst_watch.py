"""Capture public news and freeze catalyst decisions alongside a private market-hours scanner."""

import argparse
import fcntl
import json
import logging
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, time, timedelta
from threading import Event, Thread

from . import catalyst_sources
from .exchange_brief import connect, database
from .kite_capture_data import DATABASE, continuous_close
from .loader import IST
from .session_cutoff import CollectionEnded, check_collection, collection_deadline, run_collection_cli
from .workspace_activity import worker_activity
from .workspace_catalysts import persist_decisions, review_scan

LOG = logging.getLogger(__name__)


def save_new_reviews(candle_path, news_path, session, through, cursor="", *, news_at=None):
    if not candle_path.is_file():
        return cursor
    with closing(sqlite3.connect(candle_path.resolve().as_uri() + "?mode=ro", uri=True)) as cash:
        if not cash.execute("SELECT 1 FROM sqlite_master WHERE name='workspace_scans'").fetchone():
            return cursor
        records = cash.execute("""SELECT as_of, payload FROM workspace_scans
                WHERE as_of >= ? AND as_of > ? AND as_of <= ? ORDER BY as_of""",
                               (session.isoformat(), "" if news_at else cursor, through.isoformat(timespec="microseconds")))
        with closing(connect(news_path)) as news:
            for as_of, raw in records:
                cutoff = news_at if news_at and news_at >= datetime.fromisoformat(as_of) else None
                scan = review_scan(json.loads(raw), path=news_path, review_at=cutoff, require_cache=True)
                with news:
                    persist_decisions(news, scan)
                cursor = as_of
    return cursor


def watch(stop, *, once=False):
    start = datetime.now(IST)
    close = continuous_close(start.date(), cas_eligible=True)
    if close is None or start.time() < time(6):
        return
    deadline = min(datetime.combine(start.date(), close, IST) + timedelta(minutes=10), collection_deadline(start))
    if start >= deadline or stop.is_set():
        return

    def fetch(url):
        check_collection(deadline, datetime.now(IST))
        if stop.is_set():
            raise CollectionEnded()
        return catalyst_sources.fetch_public(url)

    news_path = database()
    news_path.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    lock_path = news_path.with_suffix(".catalysts.lock")
    with lock_path.open("a") as lock, worker_activity(news_path, "news", lambda: datetime.now(IST)) as phase:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        cursor = ""
        previous_check = None
        while not stop.is_set() and datetime.now(IST) < deadline:
            phase("running", "Checking due news feeds and reviewing saved stock moves.")
            try:
                checks = catalyst_sources.capture(news_path, fetch=fetch)
                if stop.is_set() or datetime.now(IST) >= deadline:
                    break
                latest_check = max((row["checked_at"] for row in checks if row["checked_at"]), default=None)
                news_at = datetime.fromisoformat(latest_check) if latest_check and latest_check != previous_check else None
                cursor = save_new_reviews(DATABASE, news_path, start.date(), datetime.now(IST), cursor, news_at=news_at)
                previous_check = latest_check
            except CollectionEnded:
                break
            except (sqlite3.Error, OSError, ValueError) as exc:
                LOG.warning("Catalyst collection will retry after %s", type(exc).__name__)
                if once:
                    raise
                state, message = "error", "The latest news review failed."
            else:
                state, message = "between", "News review finished."
            finished = datetime.now(IST)
            if once or finished >= deadline:
                break
            wake = min(finished + timedelta(seconds=45), deadline)
            phase(state, message, wake if wake < deadline else None)
            if stop.wait((wake - finished).total_seconds()):
                break


@contextmanager
def watch_with_scanner():
    from .paper_trial import watch as watch_paper_tests

    stop = Event()
    thread = Thread(target=watch, args=(stop,), name="public-catalyst-research", daemon=True)
    paper = Thread(target=watch_paper_tests, args=(stop,), name="local-paper-research", daemon=True)
    paper.start()
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=1)
        paper.join(timeout=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Run one capture and archive pass.")
    once = parser.parse_args().once
    run_collection_cli(lambda: watch(Event(), once=once))
