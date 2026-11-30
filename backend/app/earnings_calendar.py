"""Build an offline quarterly-results brief from dated eligibility and curated notices."""

import argparse
import json
import sys
from dataclasses import dataclass, fields
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from .engine import eligibility_at
from .loader import (
    DEMO_DIRECTORY, IST, DataValidationError, enum, load_universe, parse_timestamp,
    read_records, required, stamp,
)
from .models import Dataset

RULE_VERSION = "quarterly-calendar-v0.1"


@dataclass(frozen=True, slots=True)
class Notice:
    notice_id: str
    event_id: str
    symbol: str
    period: str
    status: str
    event_date: date
    published_at: datetime
    available_at: datetime
    source: str
    source_url: str | None


def parse_notice(row: dict) -> Notice:
    published, available = stamp(row, "published_at"), stamp(row, "available_at")
    if available < published:
        raise ValueError("available_at: cannot precede published_at")
    raw_date = required(row, "event_date")
    try:
        event_date = date.fromisoformat(raw_date)
    except ValueError:
        raise ValueError("event_date: expected YYYY-MM-DD") from None
    if event_date.isoformat() != raw_date:
        raise ValueError("event_date: expected YYYY-MM-DD")
    status = enum(row, "status", {"scheduled", "rescheduled", "cancelled", "published"})
    if status == "published" and event_date > published.date():
        raise ValueError("event_date: a published result cannot have a future release date")
    url = row["source_url"].strip() or None
    if url:
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("source_url: expected http(s) URL or an empty field")
    return Notice(required(row, "notice_id"), required(row, "event_id"), required(row, "symbol"),
                  required(row, "period"), status, event_date, published, available,
                  required(row, "source"), url)


def load_calendar(directory: Path | str) -> tuple[Dataset, tuple[Notice, ...]]:
    directory = Path(directory).resolve()
    errors: list[str] = []
    instruments, eligibility = load_universe(directory, errors)
    notices = read_records(directory, "earnings_notices.csv", [field.name for field in fields(Notice)],
                           parse_notice, lambda row: row.notice_id, errors)
    symbols = {item.symbol for item in instruments}
    event_identities = {}
    for notice in notices:
        if notice.symbol not in symbols:
            errors.append(f"earnings_notices.csv: {notice.notice_id}: unknown symbol {notice.symbol!r}")
        identity = (notice.symbol, notice.period)
        if event_identities.setdefault(notice.event_id, identity) != identity:
            errors.append(f"earnings_notices.csv: {notice.notice_id}: symbol or period conflicts "
                          f"with other notices for {notice.event_id!r}")
    if errors:
        raise DataValidationError(errors)
    synthetic = directory == DEMO_DIRECTORY.resolve()
    universe = Dataset(instruments, (), eligibility, (), "synthetic_demo" if synthetic else "unverified_import",
                       "Bundled synthetic fixtures" if synthetic else "Unverified local CSV import")
    return universe, notices


def brief_window(start: date) -> tuple[date, date]:
    """Today through the next weekday, including any intervening weekend."""
    try:
        end = start + timedelta(days=1)
        while end.weekday() >= 5:
            end += timedelta(days=1)
    except OverflowError:
        raise ValueError("as_of: calendar window exceeds the supported date range") from None
    return start, end


def earnings_calendar(dataset: Dataset, notices: tuple[Notice, ...], as_of: datetime) -> dict:
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must include a timezone offset")
    as_of = as_of.astimezone(IST)
    start, end = brief_window(as_of.date())

    eligibility = {item.symbol: eligibility_at(dataset, item.symbol, as_of) for item in dataset.instruments
                   if item.kind == "underlying" and item.available_at <= as_of}
    latest: dict[str, Notice] = {}
    # Apply delayed notices in publication order. Use the ID only to choose a source
    # when two notices at the same instant agree about the event.
    known = sorted((n for n in notices if n.published_at <= as_of and n.available_at <= as_of),
                   key=lambda n: (n.published_at, n.notice_id))
    for notice in known:
        previous = latest.get(notice.event_id)
        if previous and previous.published_at == notice.published_at:
            if (previous.status, previous.event_date) != (notice.status, notice.event_date):
                raise ValueError(f"earnings_notices.csv: conflicting notices {previous.notice_id!r} and "
                                 f"{notice.notice_id!r} at the same publication time for {notice.event_id!r}")
        latest[notice.event_id] = notice

    events = []
    for notice in sorted(latest.values(), key=lambda n: (n.event_date, n.symbol, n.event_id)):
        membership = eligibility.get(notice.symbol)
        if membership is None or membership.status != "eligible":
            continue
        if notice.status == "cancelled" or not start <= notice.event_date <= end:
            continue
        events.append({
            "notice_id": notice.notice_id, "event_id": notice.event_id, "symbol": notice.symbol,
            "period": notice.period, "status": notice.status, "event_date": notice.event_date.isoformat(),
            "published_at": notice.published_at.isoformat(), "available_at": notice.available_at.isoformat(),
            "source": notice.source, "source_url": notice.source_url,
            "eligibility_source": membership.source, "eligibility_available_at": membership.available_at.isoformat(),
        })
    coverage = {"eligible": 0, "ineligible": 0, "unknown": 0}
    for membership in eligibility.values():
        coverage[membership.status if membership else "unknown"] += 1
    return {
        "mode": dataset.mode, "source": dataset.source, "as_of": as_of.isoformat(),
        "rule_version": RULE_VERSION, "window_start": start.isoformat(), "window_end": end.isoformat(),
        "underlying_coverage": coverage, "events": events,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, type=Path, help="Directory with the three calendar CSVs")
    parser.add_argument("--as-of", required=True, help="ISO8601 timestamp with an explicit timezone offset")
    args = parser.parse_args()
    try:
        as_of = parse_timestamp(args.as_of, "as_of")
        dataset, notices = load_calendar(args.directory)
        result = earnings_calendar(dataset, notices, as_of)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
