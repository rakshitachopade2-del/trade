"""Join NSE cash instruments to currently listed single-stock options."""

import csv
import gzip
import io
import math
import zlib
from datetime import date, datetime
from http.client import HTTPException, HTTPSConnection

from .kite_check import CheckError
from .loader import IST

WATCHLIST = ("INFY", "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK")
INDEX_ROOTS = {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50"}
_COLUMNS = {"instrument_token", "tradingsymbol", "name", "expiry", "strike",
            "instrument_type", "segment", "exchange"}


def _download(exchange: str, authorization: str) -> bytes:
    connection = HTTPSConnection("api.kite.trade", timeout=30)
    try:
        connection.request("GET", f"/instruments/{exchange}", headers={
            "X-Kite-Version": "3", "Authorization": authorization, "Accept-Encoding": "gzip",
        })
        response = connection.getresponse()
        if response.status != 200:
            raise CheckError(f"Kite returned HTTP {response.status} for the {exchange} instrument list.")
        return response.read()
    except (HTTPException, OSError, ValueError):
        raise CheckError(f"Could not download the {exchange} instrument list.") from None
    finally:
        connection.close()


def _current_option(row: dict, day: date) -> bool:
    suffix = row["tradingsymbol"].removeprefix(row["name"])
    if suffix == row["tradingsymbol"] or not suffix[:1].isdigit() or not suffix.endswith(row["instrument_type"]):
        return False
    try:
        expiry = date.fromisoformat(row["expiry"])
        strike = float(row["strike"])
    except (TypeError, ValueError):
        return False
    return expiry >= day and math.isfinite(strike) and strike > 0


def _members(payload: bytes, exchange: str, day: date, symbols=WATCHLIST) -> dict[str, set[int]]:
    # A conflict makes both uses of the identity unusable, independent of row order.
    by_token = {}
    by_symbol = {}
    candidates = []
    raw = io.BytesIO(payload)
    stream = gzip.GzipFile(fileobj=raw) if payload.startswith(b"\x1f\x8b") else raw
    try:
        with io.TextIOWrapper(stream, encoding="utf-8-sig", newline="") as source:
            rows = csv.DictReader(source, strict=True)
            columns = rows.fieldnames or []
            if not _COLUMNS.issubset(columns) or len(set(columns)) != len(columns):
                raise CheckError(f"Unexpected columns in the {exchange} instrument list.")
            for row in rows:
                if None in row or None in row.values():
                    raise CheckError(f"Incomplete row in the {exchange} instrument list.")
                if row["exchange"] != exchange:
                    continue
                symbol = row["tradingsymbol"]
                token_text = row["instrument_token"]
                if not symbol or not token_text.isascii() or not token_text.isdecimal():
                    continue
                token = int(token_text)
                if not 0 < token <= 2**63 - 1:
                    continue
                identity = (symbol, row["name"], row["segment"], row["instrument_type"], row["expiry"], row["strike"])
                if by_token.setdefault(token, identity) != identity:
                    by_token[token] = None
                if by_symbol.setdefault(symbol, token) != token:
                    by_symbol[symbol] = None
                if exchange == "NSE":
                    if (symbols is None or symbol in symbols) and row["segment"] == "NSE" and row["instrument_type"] == "EQ":
                        candidates.append((symbol, symbol, token))
                elif ((symbols is None or row["name"] in symbols) and row["name"] and row["name"] not in INDEX_ROOTS
                      and row["segment"] == "NFO-OPT"
                      and row["instrument_type"] in {"CE", "PE"} and _current_option(row, day)):
                    candidates.append((row["name"], symbol, token))
    except (OSError, EOFError, zlib.error, UnicodeError, csv.Error, ValueError):
        raise CheckError(f"Could not read the {exchange} instrument CSV.") from None
    members = {}
    for underlying, symbol, token in candidates:
        if by_token[token] is not None and by_symbol[symbol] == token:
            members.setdefault(underlying, set()).add(token)
    return members


def load_watchlist(on_date: date, authorization: str, *, all_stocks=False) -> dict[str, int]:
    """Join today's exact NSE ticker to the underlying name on unexpired NFO options."""
    if on_date != datetime.now(IST).date():
        raise CheckError("Today's Kite instrument list can only establish membership for today in IST.")
    cash = _members(_download("NSE", authorization), "NSE", on_date, None if all_stocks else WATCHLIST)
    options = _members(_download("NFO", authorization), "NFO", on_date, cash.keys())
    if on_date != datetime.now(IST).date():
        raise CheckError("The IST date changed while reading the instrument lists. Please restart.")
    names = sorted(cash.keys() & options.keys()) if all_stocks else WATCHLIST
    return {s: next(iter(cash[s])) for s in names if s in cash and len(cash[s]) == 1 and s in options}
