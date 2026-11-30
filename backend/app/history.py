"""Read-only historical chart review from the two private, frozen local cohorts."""

from datetime import datetime, time
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException

from .chart_trial import (INPUT_FILES, STEP, build_blind_trial, interval_bars, level_revisited,
                          review_window, score_scans)
from .loader import IST, parse_timestamp
from .models import Bar

router = APIRouter(prefix="/api/history")
PRIVATE_DATA = Path(__file__).resolve().parents[2] / "private-data"
DIRECTORIES = {"october": "chart-pilot", "november": "chart-november"}


def input_versions(directory):
    versions = []
    for name in INPUT_FILES:
        stat = (directory / name).stat()
        versions.append((stat.st_ino, stat.st_mtime_ns, stat.st_size))
    return tuple(versions)


@lru_cache(maxsize=2)
def load_archive(directory, cohort, versions):
    report, index = build_blind_trial(directory, cohort)
    if input_versions(directory) != versions:
        raise ValueError("Archive inputs changed during loading.")
    return report, index


def archive(cohort):
    if cohort not in DIRECTORIES:
        raise HTTPException(404, detail="Unknown historical trial.")
    directory = PRIVATE_DATA / DIRECTORIES[cohort]
    try:
        return load_archive(directory, cohort, input_versions(directory))
    except FileNotFoundError:
        raise HTTPException(503, detail="The private files for this historical trial are missing on this computer.") from None
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        raise HTTPException(503, detail="The local historical trial inputs could not be loaded and verified.") from None


def selected_scan(report, as_of):
    try:
        timestamp = parse_timestamp(as_of).isoformat()
    except ValueError:
        raise HTTPException(422, detail="Choose a scan timestamp with a timezone offset.") from None
    for scan in report["scans"]:
        if scan["as_of"] == timestamp:
            return scan
    raise HTTPException(404, detail="This time is outside the trial's recorded scan stops.")


def provenance(report):
    return {key: report[key] for key in ("cohort", "mode", "rule_version", "sources", "archive_revision", "availability")}


def chart_bar(item: Bar):
    return {"bar_end": item.bar_end.isoformat(), "available_at": item.available_at.isoformat(),
            "open": item.open, "high": item.high, "low": item.low, "close": item.close}


@router.get("/{cohort}")
def historical_period(cohort: str):
    report, _ = archive(cohort)
    return {**provenance(report), "evaluation_start": report["evaluation_start"],
            "evaluation_end": report["evaluation_end"], "symbols": report["symbols"],
            "price_basis_check": report["price_basis_check"], "as_of_times": [s["as_of"] for s in report["scans"]]}


@router.get("/{cohort}/scan")
def historical_scan(cohort: str, as_of: str):
    report, index = archive(cohort)
    scan = selected_scan(report, as_of)
    cutoff = parse_timestamp(scan["bar_end"])
    opening = datetime.combine(cutoff.date(), time(9, 15), IST)
    known_by = parse_timestamp(scan["as_of"])
    charts = {}
    for candidate in scan["ranked"]:
        symbol = candidate["symbol"]
        bars = interval_bars(index, symbol, opening, cutoff, known_by)
        if bars is None:
            raise HTTPException(503, detail="The ranked chart lacks the required as-of candle history.")
        charts[symbol] = [chart_bar(item) for item in bars]
    return {**provenance(report), **scan, "charts": charts}


@router.get("/{cohort}/reveal")
def historical_reveal(cohort: str, as_of: str, symbol: str):
    report, index = archive(cohort)
    scan = selected_scan(report, as_of)
    candidate = next((item for item in scan["ranked"] if item["symbol"] == symbol), None)
    if candidate is None:
        raise HTTPException(404, detail="Choose a ranked stock from the selected scan.")
    cutoff = parse_timestamp(scan["bar_end"])
    first, end = review_window(cutoff)
    # Only expose this bounded window. Keep an absent candle absent.
    future_bars = []
    start = cutoff
    while start < end:
        bar = index.get((symbol, start))
        if bar is not None:
            future_bars.append(chart_bar(bar))
        start += STEP
    _, summary = score_scans(report["scans"], index)
    return {**provenance(report), "as_of": scan["as_of"], "symbol": symbol,
            "window_start": first.isoformat(), "window_end": end.isoformat(),
            "level_visited": level_revisited(index, symbol, candidate["level"], first, end),
            "future_bars": future_bars, "summary": summary}
