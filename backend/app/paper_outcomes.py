"""Evaluate a frozen direction against a later window of observed NSE cash candles."""

import sqlite3
from datetime import date, datetime, time, timedelta

from .kite_capture_data import INTERVAL, SOURCE, completed_rows, continuous_close
from .kite_check import CheckError
from .loader import IST, parse_timestamp
from .relative_moves import close_return_pct


OUTCOME_RULE_VERSION = "cash-paper-open-to-close-30m-v1"
REVIEW_DELAY = timedelta(minutes=1)
HOLD = timedelta(minutes=30)
BAR_COUNT = HOLD // INTERVAL


def _time(value):
    return parse_timestamp(value.isoformat() if isinstance(value, datetime) else value)


def entry_at(scan_as_of):
    """First exchange-aligned five-minute bar opening at least one minute after publication."""
    earliest = _time(scan_as_of) + REVIEW_DELAY
    boundary = earliest.replace(minute=earliest.minute - earliest.minute % 5, second=0, microsecond=0)
    return boundary if earliest == boundary else boundary + INTERVAL


def _observations(db, symbol, token, start, end, cutoff, source):
    # Captured bar_start keys are ISO seconds in IST. Compare receipt times at full
    # precision in Python as well, since SQLite date functions round to milliseconds.
    versions = db.execute("""SELECT bar_start,bar_end,open,high,low,close,volume,available_at
        FROM scan_candle_versions
        WHERE symbol=? AND token=? AND source=? AND bar_start>=? AND bar_start<?
          AND julianday(available_at) <= julianday(?)""",
        (symbol, token, source, start.isoformat(), end.isoformat(), cutoff.isoformat()))
    first = {}
    for stamp, ended, opening, high, low, closing, volume, receipt in versions:
        try:
            at, seen = parse_timestamp(stamp), parse_timestamp(receipt)
            if not start <= at < end or parse_timestamp(ended) != at + INTERVAL or not at + INTERVAL <= seen <= cutoff:
                continue
            if at in first and first[at][0] <= seen:
                continue
            completed_rows([[stamp, opening, high, low, closing, volume]], start.date(), seen)
        except (ValueError, CheckError):
            continue
        first[at] = (seen, opening, closing, volume)
    return first


def score_signal(cash_db: sqlite3.Connection, signal: dict, as_of: datetime) -> dict:
    """An open/close study proxy; only the first valid, observed version of each bar can score."""
    published, cutoff = _time(signal["scan_as_of"]), _time(as_of)
    session = date.fromisoformat(signal["session"])
    token, symbol, direction = signal["instrument_token"], signal["symbol"], signal["signal_direction"]
    if published > cutoff:
        raise ValueError("The signal was published after the evaluation cutoff.")
    if direction not in ("long", "short") or not symbol or type(token) is not int or not 0 < token <= 2**63 - 1:
        raise ValueError("Invalid frozen signal direction or NSE instrument identity.")
    start = entry_at(published)
    end = start + HOLD
    source = SOURCE.format(instrument_token=token)
    base = {"outcome_rule_version": OUTCOME_RULE_VERSION, "entry_at": start.isoformat(),
            "exit_at": end.isoformat(), "source": source}
    close_time = continuous_close(session, cas_eligible=True)
    if (published.date() != session or published.time() < time(9, 15) or close_time is None
            or end > datetime.combine(session, close_time, IST)
            or (signal.get("continuous_close") and end > _time(signal["continuous_close"]))):
        return {**base, "status": "ineligible", "reason": "The full window does not fit the regular cash session."}
    if cutoff < end:
        return {**base, "status": "pending", "reason": "The fixed holding window is still open."}

    first = _observations(cash_db, symbol, token, start, end, cutoff, source)
    if len(first) != BAR_COUNT:
        return {**base, "status": "missing", "reason": "Incomplete observed candles for the elapsed window.",
                "observed_bar_count": len(first)}
    opening = first[start]
    final = first[end - INTERVAL]
    if not (opening[3] and final[3]):
        return {**base, "status": "missing", "reason": "Entry or exit bar has zero reported trading volume."}
    move = close_return_pct(opening[1], final[2])
    return {**base, "status": "scored", "reason": "Six completed and observed five-minute candles.",
            "entry_price": opening[1], "exit_price": final[2],
            "entry_received_at": opening[0].isoformat(), "exit_received_at": final[0].isoformat(),
            "available_at": max(record[0] for record in first.values()).isoformat(),
            "candle_receipts": {at.isoformat(): first[at][0].isoformat() for at in sorted(first)},
            "stock_return_pct": float(move), "gross_pct": float(move if direction == "long" else -move)}
