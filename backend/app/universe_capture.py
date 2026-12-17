"""Collect, rank and publish one coherent round for the option-eligible NSE equities."""

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from http.client import HTTPException
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .cas_evidence import READ_ERRORS as CAS_READ_ERRORS, capture_cas_master, prior_cas_evidence
from .kite_capture_data import DATABASE, INTERVAL, SOURCE, collector_lock, completed_rows, continuous_close
from .kite_check import CheckError, KiteHTTPError, interactive_authorization, request_data
from .kite_watchlist import load_watchlist
from .live_scanner import assess_stock, save_membership, save_scan, timestamp
from .loader import IST, parse_timestamp
from .live_relative import INDEX_NAME, observed_market, unknown_market
from .relative_moves import RETURN_BARS
from .session_cutoff import check_collection, collection_deadline
from .sector_data import ensure_sector_roster
from .workspace_activity import worker_activity

ACTIONS_URL = "https://www.nseindia.com/api/corporates-corporateActions"
INDEX = INDEX_NAME


def now():
    return datetime.now(IST)


class HistoryFeed:
    """Space all historical request starts across workers; a 429 pauses the whole feed."""

    def __init__(self, auth):
        self.auth = auth
        self.deadline = collection_deadline(now())
        self.lock = threading.Lock()
        self.next_start = 0.0
        self.denied = False

    def candles(self, token, start, end):
        query = urlencode({"from": start.strftime("%Y-%m-%d %H:%M:%S"), "to": end.strftime("%Y-%m-%d %H:%M:%S")})
        path = f"/instruments/historical/{token}/5minute?{query}"
        for attempt in range(2):
            with self.lock:
                check_collection(self.deadline, now())
                if self.denied:
                    raise CheckError("Kite authorization expired. Sign in again from the collector.")
                time.sleep(max(0, self.next_start - time.monotonic()))
                self.next_start = time.monotonic() + 0.37
            requested = now()
            check_collection(self.deadline, requested)
            try:
                result = request_data("GET", path, authorization=self.auth)
            except KiteHTTPError as exc:
                if exc.status in {401, 403}:
                    with self.lock:
                        self.denied = True
                if exc.status == 429:
                    with self.lock:
                        self.next_start = max(self.next_start, time.monotonic() + 2)
                    if attempt == 0:
                        continue
                raise
            received = now()
            if received < requested:
                raise CheckError("The local clock moved backwards during a price request.")
            rows = result.get("candles")
            if not isinstance(rows, list):
                raise CheckError("Kite returned an invalid candle list.")
            return rows, received


def dated_rows(rows):
    by_day = {}
    for row in rows:
        try:
            if not isinstance(row, list) or len(row) != 6:
                raise ValueError
            day = parse_timestamp(row[0]).date()
        except (ValueError, TypeError):
            raise CheckError("Kite returned a malformed price timestamp or candle.") from None
        by_day.setdefault(day, []).append(row)
    return by_day


def previous_session(feed, opening):
    check_collection(collection_deadline(opening), now())
    quote = request_data("GET", "/quote/ltp?" + urlencode({"i": INDEX}), authorization=feed.auth)
    identity = quote.get(INDEX)
    token = identity.get("instrument_token") if isinstance(identity, dict) else None
    if type(token) is not int or token <= 0:
        raise CheckError("Kite could not identify the Nifty 50 session reference.")
    rows, received = feed.candles(token, opening - timedelta(days=14), opening.replace(hour=0, minute=0) - timedelta(seconds=1))
    groups = dated_rows(rows)
    if not groups or max(groups) >= opening.date():
        raise CheckError("Kite did not establish the preceding NSE session in the 14-day lookback.")
    previous = max(groups)
    bars = completed_rows(groups[previous], previous, received)
    if previous.weekday() >= 5 or len(bars) != 75:
        raise CheckError("The latest prior Nifty 50 session has incomplete or non-regular bars. Its levels cannot be used.")
    return previous, {"symbol": INDEX, "instrument_token": token, "source": SOURCE.format(instrument_token=token),
                      "session_date": previous.isoformat(), "completed_bars": len(bars),
                      "first_start": bars[0][0], "last_end": bars[-1][1], "available_at": timestamp(received)}


def action_symbols(day):
    stamp = day.strftime("%d-%m-%Y")
    url = ACTIONS_URL + "?" + urlencode({"index": "equities", "from_date": stamp, "to_date": stamp})
    try:
        req = Request(url, headers={"Accept": "application/json", "User-Agent": "TradeResearchDesk/1.0"})
        with urlopen(req, timeout=8) as response:
            rows = json.load(response)
        if not isinstance(rows, list):
            raise ValueError
        symbols = set()
        for row in rows:
            ex = datetime.strptime(row["exDate"], "%d-%b-%Y").date()
            symbol = row["symbol"]
            if not isinstance(symbol, str) or not symbol:
                raise ValueError
            if ex == day:
                symbols.add(symbol)
        status = "checked"
    except (URLError, OSError, TimeoutError, ValueError, KeyError, TypeError):
        symbols = set()
        status = "unavailable"
    return {"status": status, "source": url, "observed_at": timestamp(now()), "symbols": sorted(symbols)}


def reference_at(feed, token, day, cutoff, closing):
    # Restrict this receipt to continuous trading on the dated prior session.
    opening = datetime.combine(day, cutoff.replace(hour=9, minute=15).timetz())
    session_end = datetime.combine(day, closing, IST)
    end = session_end - timedelta(seconds=1)
    raw, received = feed.candles(token, opening, end)
    if received < cutoff or received.date() != cutoff.date():
        raise CheckError("The session changed during the reference request.")
    rows = completed_rows(raw, day, session_end)
    # completed_rows validates unique, increasing, five-minute-aligned regular bars.
    prior = None
    if len(rows) == (session_end - opening) // INTERVAL:
        prior = (day, max(r[3] for r in rows), min(r[4] for r in rows), received)
    return prior, (token, timestamp(received), rows)


def stock_at(feed, symbol, token, cutoff, prior):
    opening = cutoff.replace(hour=9, minute=15)
    rows, received = feed.candles(token, opening, cutoff - timedelta(seconds=1))
    if received < cutoff or received.date() != cutoff.date() or (prior and received < prior[3]):
        raise CheckError("The session changed during the candle request.")
    current = completed_rows(rows, cutoff.date(), cutoff)
    state, setup, price = assess_stock(symbol, token, current, prior, cutoff, received)
    return state, setup, price, received, current


def market_context(feed, cutoff, evidence):
    # One shared benchmark request at most; stocks already have their full candle response.
    start = cutoff - INTERVAL * (RETURN_BARS + 1)
    if not evidence or not evidence.get("instrument_token") or start < cutoff.replace(hour=9, minute=15):
        return unknown_market()
    token = evidence["instrument_token"]
    try:
        raw, received = feed.candles(token, start, cutoff - timedelta(seconds=1))
        rows = completed_rows(raw, cutoff.date(), cutoff)
        return observed_market(rows, token, cutoff, received)
    except (CheckError, ValueError):
        return unknown_market()


def run_round(feed, tokens, previous, priors, membership_seen, actions, path=DATABASE, previous_evidence=None,
              *, publish=None):
    clock = now()
    deadline = collection_deadline(membership_seen)
    check_collection(deadline, clock)
    opening = clock.replace(hour=9, minute=15, second=0, microsecond=0)
    end_time = continuous_close(clock.date(), cas_eligible=True)
    if end_time is None:
        raise CheckError("Normal stock session hours are unavailable for this date.")
    close = datetime.combine(clock.date(), end_time, IST)
    cutoff = opening + ((min(clock, close) - opening) // INTERVAL) * INTERVAL
    coverage, prices, receipts, candidates, batches = {}, {}, {}, [], {}
    reference_batches = {}
    excluded = set(actions["symbols"])
    market = market_context(feed, cutoff, previous_evidence)
    prior_cas = (previous_evidence or {}).get("stock_cas")
    cas_members, non_cas_members = set(), set()
    if (prior_cas and previous is not None and prior_cas["trade_date"] == previous.isoformat()
            and parse_timestamp(prior_cas["observed_at"]) <= clock):
        cas_members.update(prior_cas["members"])
        non_cas_members.update(prior_cas.get("ineligible_members", []))

    cycle_end = deadline if cutoff == close else min(deadline, cutoff + INTERVAL)

    def get_one(item):
        symbol, token = item
        prior = None if symbol in excluded else priors.get(symbol)
        reference = None
        if now() >= cycle_end:
            return symbol, "cycle_deadline", None, None, None, [], prior, reference
        try:
            if prior is None and previous is not None and symbol not in excluded:
                status = symbol in cas_members if symbol in cas_members or symbol in non_cas_members else None
                closing = continuous_close(previous, cas_eligible=status)
                if closing is not None:
                    prior, reference = reference_at(feed, token, previous, cutoff, closing)
                if now() >= cycle_end:
                    return symbol, "cycle_deadline", None, None, None, [], prior, reference
            state, setup, price, seen, rows = stock_at(feed, symbol, token, cutoff, prior)
            if symbol in excluded and price is not None:
                state = "known_ex_date"
            return symbol, state, setup, price, seen, rows, prior, reference
        except (CheckError, ValueError):
            return symbol, "price_request_failed", None, None, None, [], prior, reference

    with ThreadPoolExecutor(max_workers=4) as workers:
        for symbol, state, setup, price, seen, rows, prior, reference in workers.map(get_one, tokens.items()):
            coverage[symbol] = state
            if prior is not None:
                priors[symbol] = prior
            if reference is not None:
                reference_batches[symbol] = reference
            if price is not None:
                prices[symbol] = price
            if seen is not None:
                receipts[symbol] = timestamp(seen)
                batches[symbol] = (tokens[symbol], rows)
            if setup is not None:
                candidates.append(setup)
    observed = now()
    if observed.date() != cutoff.date():
        raise CheckError("The trading date changed. Restart the collector for the new session.")
    output = save_scan if publish is None else publish
    snapshot = output(path, cutoff, observed, previous, membership_seen, coverage, candidates, prices, receipts, actions,
                      input_batches=batches, previous_evidence=previous_evidence, market_context=market, prior_levels=priors,
                      reference_batches=reference_batches)
    if feed.denied:
        raise CheckError("The Kite session expired during the scan. Sign in again to resume.")
    return snapshot, cutoff


def run_universe(watch=False, sync_only=False):
    today = now()
    if today >= collection_deadline(today):
        print("Live collection has ended for today at 15:30 IST.")
        return 0
    first = today.replace(hour=9, minute=20, second=0, microsecond=0)
    earliest = first.replace(hour=6, minute=0) if watch else first
    if not sync_only and (today.weekday() >= 5 or today < earliest):
        print(f"Run on a trading weekday at or after {earliest:%H:%M} IST. --sync-universe can run before the open.")
        return 0
    with collector_lock(DATABASE):
        if sync_only:
            return collect_session(watch, sync_only, today, first)
        with worker_activity(DATABASE, "charts", now) as phase:
            return collect_session(watch, sync_only, today, first, phase=phase)


def dated_cas_reference(day, tokens):
    record = prior_cas_evidence(day, now())
    if record is None:
        try:
            record = capture_cas_master(day)
        except (*CAS_READ_ERRORS, HTTPException):
            return None
    return {**record, "members": sorted(record["members"].intersection(tokens)),
            "ineligible_members": sorted(record["ineligible_members"].intersection(tokens))}


def collect_session(watch, sync_only, today, first, *, auth=None, phase=None, publish=None, preview=None):
    deadline = collection_deadline(today)
    if now() >= deadline:
        return 0
    if auth is None:
        if phase:
            phase("waiting", "Waiting for Kite sign-in.")
        auth = interactive_authorization()
    clock = now()
    # A late sign-in leaves too little time to prepare a separate preview.
    prepare = first if first - clock < timedelta(seconds=30) else first - timedelta(minutes=5, seconds=30)
    if watch and not sync_only and clock < prepare:
        if phase:
            phase("waiting", "Signed in. Preparing for opening quotes.", prepare)
        print("Signed in. Opening quotes from 09:15 IST, completed candles from 09:20.", flush=True)
        while clock < prepare:
            time.sleep(min(60, (prepare - clock).total_seconds()))
            clock = now()
    if clock.date() != today.date():
        raise CheckError("The date changed after sign-in. Restart to obtain today's instrument list.")
    if clock >= deadline:
        return 0
    if phase:
        phase("running", "Checking today's stock-options roster.")
    tokens = load_watchlist(today.date(), auth, all_stocks=True)
    observed = now()
    if observed.date() != today.date():
        raise CheckError("The date changed during sign-in. Restart to obtain today's instrument list.")
    if not tokens:
        raise CheckError("No NSE cash equity matched a current stock option. Universe was not updated.")
    if publish is None:
        save_membership(DATABASE, today.date(), observed, tokens)
    print(f"Verified {len(tokens)} option-eligible stock underlyings at {observed:%H:%M:%S} IST.", flush=True)
    if sync_only:
        return 0
    if not ensure_sector_roster(DATABASE):
        print("Sector data unavailable. Continuing the market scan.", flush=True)
    feed = HistoryFeed(auth)
    opening = first.replace(minute=15)
    closing = continuous_close(today.date(), cas_eligible=True)
    if closing is None:
        raise CheckError("Normal stock session hours are unavailable for this date.")
    previous = None
    evidence = None
    next_reference_check = 0.0
    next_cas_check = 0.0
    actions = None
    next_action_check = 0.0
    priors = {}
    if watch and now() < first:
        from .opening_quotes import capture

        actions = action_symbols(today.date())
        next_action_check = time.monotonic() + (3600 if actions["status"] == "checked" else 0)
        if publish is None or preview is not None:
            capture(DATABASE, auth, tokens, observed, actions, first, clock=now, sleep=time.sleep, phase=phase,
                    emit=preview)
        else:
            if phase:
                phase("waiting", "Signed in. Waiting for the first completed candle.", first)
            time.sleep(max(0, (first - now()).total_seconds()))
    while now() < deadline:
        if phase:
            phase("running", "Collecting completed candles and ranking stock charts.")
        if now().date() != today.date():
            raise CheckError("The trading date changed. Restart the collector for the new session.")
        if actions is None or time.monotonic() >= next_action_check:
            actions = action_symbols(today.date())
            print(f"NSE ex-date source: {actions['status']}.", flush=True)
            next_action_check = time.monotonic() + (3600 if actions["status"] == "checked" else 900)
        if previous is None and time.monotonic() >= next_reference_check:
            try:
                previous, evidence = previous_session(feed, opening)
                print(f"Previous regular NSE session: {previous}.", flush=True)
            except CheckError as exc:
                if feed.denied or isinstance(exc, KiteHTTPError) and exc.status in {401, 403}:
                    raise
                print(f"Previous-session reference unavailable: {exc}", flush=True)
                next_reference_check = time.monotonic() + 900
        if (previous and continuous_close(previous, cas_eligible=None) is None
                and not evidence.get("stock_cas") and time.monotonic() >= next_cas_check):
            record = dated_cas_reference(previous, tokens)
            if record is not None:
                evidence = {**evidence, "stock_cas": record}
            else:
                print("Prior cash-session eligibility unavailable. Prior levels are withheld.", flush=True)
                next_cas_check = time.monotonic() + 900
        options = {} if publish is None else {"publish": publish}
        snapshot, cutoff = run_round(feed, tokens, previous, priors, observed, actions,
                                     previous_evidence=evidence, **options)
        print(f"{cutoff:%H:%M} IST | screened {snapshot['screened']}/{len(tokens)} | qualified {snapshot['qualified']}"
              f" | {snapshot['message']}", flush=True)
        if not watch or cutoff.time() == closing:
            return 0
        next_round = min(deadline, cutoff + INTERVAL + timedelta(seconds=10))
        if phase:
            phase("between", "Latest chart scan published.", next_round if next_round < deadline else None)
        time.sleep(max(0, (next_round - now()).total_seconds()))
    return 0
