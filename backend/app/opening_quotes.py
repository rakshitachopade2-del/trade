"""Short-lived, descriptive quote preview before the first full candle scan."""

from contextlib import closing
from datetime import datetime, time, timedelta
import json
import math
import sqlite3
from urllib.parse import urlencode

from . import live_scanner as live, opening_moves, sector_data
from .kite_check import CheckError, request_data
from .loader import IST, parse_timestamp

RULE = "opening-quote-preview-v1"
SOURCE = "Kite Connect v3 /quote · provisional NSE cash quotes"
CADENCE = timedelta(seconds=30)
MAX_AGE = timedelta(minutes=4)


def exchange_time(value):
    # Kite documents a local exchange time without offset for quote packets.
    stamp = datetime.fromisoformat(value)
    return stamp.astimezone(IST) if stamp.tzinfo else stamp.replace(tzinfo=IST)


def valid_price(value):
    return type(value) in (float, int) and math.isfinite(value) and value > 0


def preview(payload, tokens, membership_at, actions, received, roster):
    opening = datetime.combine(received.date(), time(9, 15), IST)
    checked = parse_timestamp(actions["observed_at"])
    if (not opening <= received < opening + timedelta(minutes=5) or actions["status"] != "checked"
            or not membership_at.date() == checked.date() == received.date()
            or max(checked, membership_at) > received or
            (roster and parse_timestamp(roster["as_of"]) > received)):
        return None
    stocks, times = {}, {}
    stamp = live.timestamp(received)
    for symbol, token in tokens.items():
        if symbol in actions["symbols"]:
            continue
        try:
            quote = payload["NSE:" + symbol]
            last = quote["last_price"]
            base = quote["ohlc"]
            traded, packet = exchange_time(quote["last_trade_time"]), exchange_time(quote["timestamp"])
            if (type(quote["instrument_token"]) is not int or quote["instrument_token"] != token
                    or not opening <= traded <= packet <= received or received - traded > CADENCE
                    or not valid_price(last) or not valid_price(base["open"])):
                continue
            prior = base.get("close")
            stocks[symbol] = dict(opening=base["open"], last=last, receipt=stamp, prior_end=None,
                                  prior_close=prior if valid_price(prior) else None)
            times[symbol] = dict(quote_at=packet.isoformat(), last_trade_at=traded.isoformat())
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
    if not stocks:
        return None
    result = opening_moves.build(None, {})
    result.update(preview=True, source=SOURCE, rule_version=RULE, actions_source=actions["source"])
    for name in ("gap", "since_open"):
        window = opening_moves.summary(name, stocks, as_of=stamp, end=received, roster=roster,
                                       universe_as_of=live.timestamp(membership_at),
                                       actions_as_of=actions["observed_at"], preview=True)
        for item in window["sector_top"] + window["stock_top"]:
            item.update(times[item["symbol"]])
        result["windows"][name] = window
    return result


def capture(path, auth, tokens, membership_at, actions, first, *, clock, sleep, phase, emit=None):
    """One batch per interval on an already signed-in watch. Never delay the candle scan for a retry."""
    opening = first - timedelta(minutes=5)
    enabled = actions["status"] == "checked" and 0 < len(tokens) <= 500
    query = urlencode([("i", "NSE:" + symbol) for symbol in sorted(tokens)])
    while (at := clock()) < first:
        wake = first
        if at < opening:
            wake = opening
        elif enabled and first - at > timedelta(seconds=17):
            try:
                if phase:
                    phase("running", "Checking provisional opening quotes.")
                response = request_data("GET", "/quote?" + query, authorization=auth)
                received = clock()
                if received < at:
                    raise CheckError("Quote receipt preceded the request.")
                try:
                    roster = sector_data.roster_at(path, received)
                except opening_moves.READ_ERRORS:
                    roster = None
                data = preview(response, tokens, membership_at, actions, received, roster)
                if data and emit is not None:
                    emit(data)
                elif data:
                    with closing(sqlite3.connect(path, timeout=1)) as db, db:
                        db.execute("""CREATE TABLE IF NOT EXISTS opening_quotes (
                            received TEXT PRIMARY KEY, summary TEXT NOT NULL)""")
                        db.execute("INSERT INTO opening_quotes VALUES (?,?)",
                                   (live.timestamp(received), json.dumps(data, allow_nan=False)))
                wake = min(first, received + CADENCE)
            except (CheckError, *opening_moves.READ_ERRORS):
                enabled = False
                print("Opening quotes unavailable. The completed-candle scan will continue.", flush=True)
        if phase:
            phase("waiting", "Waiting for the next opening check." if wake < first else
                  "Waiting for the first completed five-minute candle.", wake)
        sleep(max(0, (wake - clock()).total_seconds()))


def read(path, now):
    """Read a recent quote summary only during the live opening transition."""
    if not time(9, 15) <= now.time() < time(9, 24):
        return None
    try:
        row = live.read_row(path, "opening_quotes", """SELECT received,summary FROM opening_quotes
            WHERE received<=? ORDER BY received DESC LIMIT 1""", (live.timestamp(now),))
        if row and now - parse_timestamp(row[0]) <= MAX_AGE:
            data = json.loads(row[1])
            if (data["rule_version"] == RULE and data["source"] == SOURCE and data["preview"] is True
                    and all(data["windows"][w]["as_of"] == row[0] for w in ("since_open", "gap"))):
                return data
    except opening_moves.READ_ERRORS:
        pass
    return None
