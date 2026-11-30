"""Local observations of completed, regular-session five-minute NSE cash candles."""

import math
import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import date, datetime, time, timedelta
from pathlib import Path

from .kite_check import CheckError
from .loader import IST, parse_timestamp

INTERVAL = timedelta(minutes=5)
SOURCE = "Kite Connect v3 /instruments/historical/{instrument_token}/5minute"
ELIGIBILITY_SOURCE = "Kite Connect v3 /instruments/NSE and /instruments/NFO"
CASH_FEED = "Kite Connect v3 · completed five-minute NSE cash candles"
CAPTURE_VERSION = "kite-cash-5m-v1"
DATABASE = Path(__file__).resolve().parents[2] / "private-data" / "kite" / "cash-candles.sqlite"


def continuous_close(day: date, *, cas_eligible: bool | None, regular: bool = True) -> time | None:
    """NSE normal cash trading only. Indexed prices have their own session validation.

    NSE/CMTR/74466 and NSE/CMTR/77355. During the initial CAS regime a
    caller must supply the stock's eligibility for this specific day.
    """
    if not regular or day.weekday() >= 5:
        return None
    if date(2026, 8, 3) <= day < date(2026, 12, 7):
        if cas_eligible is None:
            return None
        if cas_eligible:
            return time(15, 15)
    return time(15, 30)


@contextmanager
def collector_lock(db_path):
    """Share the local Kite market-data request budget across Terminal launches."""
    import fcntl  # The private regular-session collector runs on the user's Mac.
    db_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor = os.open(db_path.with_suffix(".collector.lock"), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise CheckError("A Kite collector is already running. Use its Terminal window.") from None
        yield
    finally:
        os.close(descriptor)

# Keep raw receipts so two collectors committing out of receipt order cannot lose a correction.
# The view collapses successive equal prices while preserving A -> B -> A revisions.
TABLE_SQL = """
CREATE TABLE IF NOT EXISTS candle_receipts (
    symbol TEXT NOT NULL, instrument_token INTEGER NOT NULL, session_date TEXT NOT NULL,
    bar_start TEXT NOT NULL, bar_end TEXT NOT NULL, requested_at TEXT NOT NULL,
    available_at TEXT NOT NULL, eligibility_observed_at TEXT NOT NULL,
    open REAL NOT NULL, high REAL NOT NULL, low REAL NOT NULL, close REAL NOT NULL,
    volume INTEGER NOT NULL, source TEXT NOT NULL, eligibility_source TEXT NOT NULL,
    capture_version TEXT NOT NULL,
    PRIMARY KEY (symbol, instrument_token, bar_start, available_at)
) WITHOUT ROWID
"""
VIEW_SQL = """
CREATE VIEW IF NOT EXISTS candle_observations AS
SELECT r.* FROM candle_receipts r
LEFT JOIN candle_receipts p
  ON (p.symbol, p.instrument_token, p.bar_start) = (r.symbol, r.instrument_token, r.bar_start)
 AND p.available_at = (
    SELECT MAX(available_at) FROM candle_receipts
    WHERE (symbol, instrument_token, bar_start) = (r.symbol, r.instrument_token, r.bar_start)
      AND available_at < r.available_at
 )
WHERE p.available_at IS NULL OR (r.open, r.high, r.low, r.close, r.volume, r.capture_version)
                             != (p.open, p.high, p.low, p.close, p.volume, p.capture_version)
"""


def completed_rows(rows: list, session: date, cutoff: datetime) -> list[tuple]:
    if not isinstance(rows, list):
        raise CheckError("Kite returned an invalid candle list.")
    session_open = datetime.combine(session, time(9, 15), IST)
    session_close = datetime.combine(session, time(15, 30), IST)
    previous = None
    completed = []
    for row in rows:
        if not isinstance(row, list) or len(row) != 6:
            raise CheckError("Kite returned an invalid five-minute candle format.")
        timestamp, opening, high, low, close, volume = row
        try:
            start = parse_timestamp(timestamp)
        except ValueError:
            raise CheckError("Kite returned a candle with an invalid timestamp.") from None
        if (not session_open <= start < session_close or start.minute % 5 or start.second
                or start.microsecond or (previous is not None and start <= previous)):
            raise CheckError("Kite returned a misdated, unaligned, duplicate or out-of-order candle.")
        previous = start
        end = start + INTERVAL
        if end > cutoff:
            continue
        try:
            valid_prices = all(type(p) in (int, float) and math.isfinite(p) and p > 0
                               for p in (opening, high, low, close))
        except OverflowError:
            valid_prices = False
        if (not valid_prices or not low <= opening <= high or not low <= close <= high
                or type(volume) is not int or not 0 <= volume <= 2**63 - 1):
            raise CheckError("Kite returned invalid candle prices or volume.")
        completed.append((start.isoformat(), end.isoformat(), float(opening), float(high), float(low),
                          float(close), volume))
    return completed


def save_candles(db_path: Path, symbol: str, token: int, session: date, rows: list,
                 requested_at: datetime, received_at: datetime,
                 eligibility_observed_at: datetime, *, complete_through: datetime | None = None) -> tuple[int, int]:
    """Atomically save one symbol's response. Return completed bars and new price observations."""
    times = (requested_at, received_at, eligibility_observed_at)
    if any(t.tzinfo is None or t.utcoffset() is None for t in times):
        raise CheckError("Capture timestamps must include timezone offsets.")
    requested_at, received_at, eligibility_observed_at = (t.astimezone(IST) for t in times)
    if not eligibility_observed_at <= requested_at <= received_at:
        raise CheckError("The capture clock moved backwards.")
    if requested_at.date() != session or eligibility_observed_at.date() != session:
        raise CheckError("The instrument list and candle request must belong to the capture session.")
    if not symbol or type(token) is not int or not 0 < token <= 2**63 - 1:
        raise CheckError("Missing or invalid NSE cash instrument identity.")

    if complete_through is not None and (complete_through.tzinfo is None or complete_through.utcoffset() is None):
        raise CheckError("The candle cutoff must include a timezone offset.")
    cutoff = requested_at if complete_through is None else min(requested_at, complete_through)
    completed = completed_rows(rows, session, cutoff)
    requested, available, eligible = (t.isoformat() for t in (requested_at, received_at, eligibility_observed_at))
    new_observations = 0
    try:
        db_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        # SQLite inherits the existing file mode when creating its temporary journal.
        os.close(os.open(db_path, os.O_RDWR | os.O_CREAT, 0o600))
        with closing(sqlite3.connect(db_path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(TABLE_SQL)
            db.execute(VIEW_SQL)
            for start, end, opening, high, low, close, volume in completed:
                identity = (symbol, token, start)
                prices = (opening, high, low, close, volume)
                prev = db.execute("""
                    SELECT open, high, low, close, volume, capture_version, available_at,
                           requested_at, eligibility_observed_at FROM candle_receipts
                    WHERE (symbol, instrument_token, bar_start) = (?, ?, ?) AND available_at <= ?
                    ORDER BY available_at DESC LIMIT 1
                """, (*identity, available)).fetchone()
                if prev and prev[6] == available:
                    if prev != (*prices, CAPTURE_VERSION, available, requested, eligible):
                        raise CheckError("Conflicting candle receipts share an observation time.")
                    continue
                db.execute("""
                    INSERT INTO candle_receipts
                        (symbol, instrument_token, session_date, bar_start, bar_end, requested_at,
                         available_at, eligibility_observed_at, open, high, low, close, volume,
                         source, eligibility_source, capture_version)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (symbol, token, session.isoformat(), start, end, requested, available, eligible,
                      *prices, SOURCE.format(instrument_token=token), ELIGIBILITY_SOURCE, CAPTURE_VERSION))
                if prev is None or prev[:6] != (*prices, CAPTURE_VERSION):
                    new_observations += 1
    except (OSError, sqlite3.Error) as exc:
        raise CheckError("Could not write the local candle database. Check its path and available disk space.") from exc
    return len(completed), new_observations
