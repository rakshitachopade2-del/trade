"""Collect completed five-minute NSE stock candles for the research desk or five-stock pilot."""

import argparse
import sqlite3
import sys
import time
from datetime import datetime, time as wall_time, timedelta
from urllib.parse import urlencode

from .kite_capture_data import DATABASE, INTERVAL, collector_lock, continuous_close, save_candles
from .kite_check import CheckError, interactive_authorization, request_data
from .kite_watchlist import WATCHLIST, load_watchlist
from .loader import IST
from .session_cutoff import check_collection, collection_deadline, run_collection_cli


PUBLICATION_DELAY = timedelta(seconds=10)


def now():
    return datetime.now(IST)


def capture_round(tokens, authorization, eligibility_observed_at, opening, closing, database):
    # A common cutoff makes coverage comparable even if a request crosses a bar boundary.
    cutoff = min(now(), closing)
    expected = (cutoff - opening) // INTERVAL
    end = opening + expected * INTERVAL
    params = urlencode({"from": opening.strftime("%Y-%m-%d %H:%M:%S"),
                        "to": (end - timedelta(seconds=1)).strftime("%Y-%m-%d %H:%M:%S")})
    counts = []
    new_observations = 0
    complete = True
    deadline = collection_deadline(opening)
    for index, (symbol, token) in enumerate(tokens.items()):
        if index:
            time.sleep(0.4)  # Kite allows three historical requests per second.
        requested = now()
        check_collection(deadline, requested)
        if requested.date() != opening.date():
            raise CheckError("The session date changed. Restart the collector for the new session.")
        try:
            data = request_data("GET", f"/instruments/historical/{token}/5minute?{params}",
                                authorization=authorization)
            received = now()
            observed, added = save_candles(database, symbol, token, opening.date(), data.get("candles"),
                                           requested, received, eligibility_observed_at, complete_through=end)
        except CheckError as exc:
            raise CheckError(f"{symbol}: {exc}") from None
        counts.append(f"{symbol} {observed}/{expected}")
        if observed != expected:
            complete = False
        new_observations += added
    print(f"Bars through {end:%H:%M} IST | {', '.join(counts)} | new observations {new_observations}",
          flush=True)
    return end, complete


def collect(watch=False):
    today = now()
    opening = datetime.combine(today.date(), wall_time(9, 15), IST)
    end_time = continuous_close(today.date(), cas_eligible=True)
    if today >= collection_deadline(today):
        print("Live collection has ended for today at 15:30 IST.")
        return 0
    if end_time is None or today < opening + INTERVAL:
        print("Run on a trading weekday at or after 09:20 IST, when the first five-minute bar has closed.")
        return 0

    with collector_lock(DATABASE):
        return collect_pilot(watch, today, opening, datetime.combine(today.date(), end_time, IST))


def collect_pilot(watch, today, opening, closing):
    deadline = collection_deadline(today)
    authorization = interactive_authorization()
    if now() >= deadline:
        return 0
    tokens = load_watchlist(today.date(), authorization)
    eligibility_observed_at = now()
    if not tokens:
        raise CheckError("No pilot stock matched an NSE equity and an unexpired listed NSE option in Kite.")
    print(f"Matched {len(tokens)}/{len(WATCHLIST)} pilot stocks. Local database: {DATABASE}", flush=True)
    missing = [symbol for symbol in WATCHLIST if symbol not in tokens]
    if missing:
        print(f"Excluded by instrument lookup: {', '.join(missing)}", flush=True)

    while now() < deadline:
        end, complete = capture_round(tokens, authorization, eligibility_observed_at, opening, closing, DATABASE)
        if not watch or end == closing:
            if not complete:
                print("Coverage is incomplete. Rerun today to pick up any bars Kite publishes later.", flush=True)
            return 0 if complete else 1
        # Sleeping through a boundary is fine: each round reloads the session to date.
        next_fetch = min(end + INTERVAL + PUBLICATION_DELAY, deadline)
        time.sleep(max(0, (next_fetch - now()).total_seconds()))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true", help="Repeat after each five-minute close through the continuous cash session.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--universe", action="store_true", help="Rank all matched option-listed NSE stocks for the workspace.")
    mode.add_argument("--sync-universe", action="store_true", help="Record current stock-options membership without candle requests.")
    args = parser.parse_args()
    if args.sync_universe and args.watch:
        parser.error("--sync-universe is a one-time operation")
    return run_collection_cli(lambda: run(args))


def run(args):
    try:
        if args.universe or args.sync_universe:
            from .universe_capture import run_universe
            if args.universe and args.watch:
                from .catalyst_watch import watch_with_scanner
                with watch_with_scanner():
                    return run_universe(True, False)
            return run_universe(args.watch, args.sync_universe)
        return collect(args.watch)
    except CheckError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (sqlite3.Error, OSError):
        print("The local scan could not be saved. Check the private data directory and retry.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Capture stopped. Previously saved observations are available locally.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
