"""Dated Nifty 500 broad-sector observations, independent of the Kite price store."""

from contextlib import closing
import csv
from datetime import datetime
import hashlib
from http.client import HTTPException
import io
import os
import sqlite3
from urllib.request import Request, urlopen

from .kite_capture_data import DATABASE
from .loader import IST, parse_timestamp, required
from .session_cutoff import collection_deadline, run_collection_cli

SOURCE_URL = "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"
LIMIT = 1024 * 1024


def parse_sectors(raw):
    # NSE Indices calls the CSV column Industry, but its values are broad sectors.
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    if not {"Series", "Symbol", "Industry", "ISIN Code"}.issubset(reader.fieldnames or []):
        raise ValueError("Unexpected Nifty 500 file.")
    sectors, symbols = {}, set()
    for row in reader:
        if required(row, "Series") != "EQ":
            continue
        symbol = required(row, "Symbol")
        if symbol in symbols or not required(row, "ISIN Code").startswith("IN"):
            raise ValueError("Ambiguous Nifty 500 equity.")
        symbols.add(symbol)
        sector = (row.get("Industry") or "").strip()
        if sector and sector.upper() not in {"-", "N/A", "NA", "UNKNOWN"}:
            sectors[symbol] = sector
    if not sectors:
        raise ValueError("Empty Nifty 500 file.")
    return sectors


def download():
    request = Request(SOURCE_URL, headers={"User-Agent": "TradeResearchDesk/1.0"})
    with urlopen(request, timeout=8) as response:
        raw = response.read(LIMIT + 1)
        if response.geturl() != SOURCE_URL or len(raw) > LIMIT:
            raise ValueError("Unexpected Nifty 500 response.")
        return raw


def ensure_sector_roster(path=DATABASE, *, fetch=download, clock=lambda: datetime.now(IST)):
    """Capture at most one successful copy per session. A failed attempt can be retried."""
    started = clock()
    deadline = collection_deadline(started)
    if started >= deadline:
        return False
    day = started.date().isoformat()
    cache = path.with_suffix(".sectors.sqlite3")
    try:
        cache.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.close(os.open(cache, os.O_CREAT | os.O_RDWR, 0o600))
        # This independent file serializes fetches without delaying chart reads or writes.
        with closing(sqlite3.connect(cache, timeout=10)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS sector_rosters (
                session TEXT PRIMARY KEY, observed_at TEXT NOT NULL, source TEXT NOT NULL,
                sha256 TEXT NOT NULL, csv BLOB NOT NULL)""")
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT observed_at,source,sha256,csv FROM sector_rosters WHERE session=?",
                                  (day,)).fetchone()
            if existing:
                return _verified_roster(existing, clock()) is not None
            if clock() >= deadline:
                return False
            raw = fetch()
            parse_sectors(raw)
            received = clock()
            if not started <= received < deadline:
                return False
            db.execute("INSERT INTO sector_rosters VALUES (?,?,?,?,?)",
                       (day, received.isoformat(), SOURCE_URL, hashlib.sha256(raw).hexdigest(), raw))
        return True
    except (OSError, HTTPException, sqlite3.Error, TypeError, ValueError, csv.Error):
        return False


def roster_at(path, observed):
    """A newer membership list must never leak into an earlier price screen."""
    cache = path.with_suffix(".sectors.sqlite3")
    if not cache.is_file():
        return None
    with closing(sqlite3.connect(cache.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        record = db.execute("SELECT observed_at,source,sha256,csv FROM sector_rosters WHERE session=?",
                            (observed.date().isoformat(),)).fetchone()
    return _verified_roster(record, observed) if record else None


def _verified_roster(record, observed):
    stamp, url, digest, raw = record
    received = parse_timestamp(stamp)
    if (url != SOURCE_URL or received.date() != observed.date() or received > observed
            or hashlib.sha256(raw).hexdigest() != digest):
        return None
    return {"as_of": stamp, "source_sha256": digest, "sectors": parse_sectors(raw)}


def main():
    if not ensure_sector_roster():
        print("Nifty 500 sectors unavailable. Market comparisons are still available.")
        return 1
    print("Saved today's Nifty 500 sector reference.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_collection_cli(main))
