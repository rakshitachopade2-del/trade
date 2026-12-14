"""One-shot public-source research, shared by the local desk and the opt-in alarm."""

import argparse
import json
import sqlite3
from datetime import datetime

from . import catalyst_sources, exchange_brief
from .catalyst_watch import save_new_reviews
from .earnings_release_sources import locked
from .kite_capture_data import DATABASE
from .session_cutoff import check_collection, collection_deadline, run_collection_cli
from .workspace_activity import worker_activity


def check_news():
    """Force a new source check and recompute later evidence for today's saved scans."""
    path = exchange_brief.database()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    started = exchange_brief.now_ist()
    deadline = collection_deadline(started)

    def fetch(url):
        check_collection(deadline, exchange_brief.now_ist())
        return catalyst_sources.fetch_public(url)

    # The scanner's own per-feed-batch lock protects its capture even when it
    # predates this release. The extra lock covers simultaneous manual reviews.
    with locked(path.with_suffix(".review.lock"), wait=False), worker_activity(
        path, "news", exchange_brief.now_ist
    ) as phase:
        phase("running", "Checking public news and filings for saved stock moves.")
        try:
            checks = catalyst_sources.capture(path, force=True, fetch=fetch, wait=False)
        except BlockingIOError:
            # A scheduled capture is already checking these feeds. Let its
            # activity marker stand rather than reporting a failed manual run.
            return None
        through = exchange_brief.now_ist()
        check_collection(deadline, through)
        checked = max(datetime.fromisoformat(row["checked_at"]) for row in checks)
        save_new_reviews(DATABASE, path, started.date(), through, news_at=checked)
        statuses = {row["status"] for row in checks}
        if statuses == {"ok"}:
            return "complete", "News and filings checked."
        if statuses.isdisjoint({"ok", "partial"}):
            return "error", "No current news sources could be verified."
        return "partial", "News and filings checked with partial coverage."


def run_job(job):
    now = exchange_brief.now_ist()
    check_collection(collection_deadline(now), now)
    try:
        if job == "earnings":
            brief = exchange_brief.collect(clock=exchange_brief.now_ist)
            state = {"ready": "complete", "partial": "partial", "unavailable": "error"}[brief["status"]]
            message = brief["message"]
        elif job == "news":
            result = check_news()
            if result is None:
                raise BlockingIOError
            state, message = result
        else:
            raise ValueError("Unsupported research job.")
    except BlockingIOError:
        state, message = "busy", "An analysis is already in progress."
    except (OSError, sqlite3.Error, ValueError):
        state, message = "error", "Research stopped before completion. Check the local store and try again."
    return dict(job=job, state=state, message=message, finished_at=exchange_brief.now_ist().isoformat())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", choices=("earnings", "news"))
    args = parser.parse_args()
    print(json.dumps(run_job(args.job)), flush=True)


if __name__ == "__main__":
    run_collection_cli(main)
