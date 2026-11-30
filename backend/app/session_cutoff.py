"""Daily stop time for automatic collection on the research desk."""

import os
import signal
from datetime import datetime, time
from threading import Timer

from .loader import IST

COLLECTION_END = time(15, 30)


def collection_deadline(at: datetime) -> datetime:
    return datetime.combine(at.astimezone(IST).date(), COLLECTION_END, IST)


class CollectionEnded(Exception):
    """The session cutoff was reached before the next unit of work."""


def check_collection(deadline: datetime, now: datetime) -> None:
    if now >= deadline:
        raise CollectionEnded


def run_collection_cli(main):
    """Apply the cutoff to a dedicated foreground collector, including blocked I/O."""
    now = datetime.now(IST)
    deadline = collection_deadline(now)
    if now >= deadline:
        print("Automatic collection is closed for the day (15:30 IST).", flush=True)
        return 0

    # A session process may be blocked in a login prompt or network call. SQLite
    # rolls back uncommitted transactions when the process exits at the deadline.
    seconds = (deadline - now).total_seconds()
    if hasattr(signal, "setitimer"):
        previous = signal.signal(signal.SIGALRM, lambda *_: os._exit(0))
        signal.setitimer(signal.ITIMER_REAL, seconds)
        try:
            return main()
        except CollectionEnded:
            return 0
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)
    timer = Timer(seconds, os._exit, args=(0,))
    timer.daemon = True
    timer.start()
    try:
        return main()
    except CollectionEnded:
        return 0
    finally:
        timer.cancel()
