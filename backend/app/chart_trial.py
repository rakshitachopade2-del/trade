"""Replay fixed stock-chart experiments on privately stored historical cash candles."""

import argparse
import hashlib
import json
from collections import Counter
from datetime import date, datetime, time, timedelta
from pathlib import Path

from .chart_patterns import chart_priority, chart_setup
from .loader import IST, DataValidationError, bar, eligibility, enum, read_records, required, stamp
from .models import Bar, Eligibility

OCTOBER_STOCKS = ("HDFCBANK", "ICICIBANK", "INFY", "RELIANCE", "TCS")
NOVEMBER_STOCKS = OCTOBER_STOCKS + ("AXISBANK", "SBIN", "ITC", "LT", "BHARTIARTL", "MARUTI", "HINDUNILVR")
COHORTS = {
    "october": (OCTOBER_STOCKS, date(2025, 10, 13), date(2025, 10, 24)),
    "november": (NOVEMBER_STOCKS, date(2025, 11, 3), date(2025, 11, 21)),
}
STEP = timedelta(minutes=5)
LAG = timedelta(minutes=1)
VERSION = "cash-level-review-v0.1"
INPUT_FILES = ("market_bars.csv", "market_provenance.json", "membership.csv",
               "membership_sessions.csv", "membership_ex_dates.csv")


def archive_bar(row):
    # Preserve genuine observation times when present. Explicitly model latency for archives.
    if "available_at" not in row:
        row = {**row, "available_at": (stamp(row, "bar_end") + LAG).isoformat()}
    result = bar(row)
    if result.available_at < result.bar_end:
        raise ValueError("available_at precedes the completed candle")
    return result


def read_inputs(directory):
    errors = []
    bar_fields = [name for name in Bar.__dataclass_fields__ if name != "available_at"]
    prices = read_records(directory, "market_bars.csv", bar_fields, archive_bar,
                          lambda b: (b.symbol, b.bar_start), errors)
    members = read_records(directory, "membership.csv", list(Eligibility.__dataclass_fields__),
                           eligibility, lambda e: (e.symbol, e.effective_from, e.available_at), errors)
    sessions = read_records(directory, "membership_sessions.csv", ["date", "kind"],
                            lambda r: (date.fromisoformat(required(r, "date")), enum(r, "kind", {"regular", "special"})),
                            lambda s: s[0], errors)

    def action(row):
        return (required(row, "symbol"), date.fromisoformat(required(row, "date")),
                date.fromisoformat(required(row, "known_on")), required(row, "source"))

    actions = read_records(directory, "membership_ex_dates.csv", ["symbol", "date", "known_on", "source"],
                           action, lambda a: (a[0], a[1], a[3]), errors)
    if not prices or not members or not sessions:
        errors.append("Expected populated candle, eligibility and session inputs.")
    if errors:
        raise DataValidationError(errors)
    return prices, members, sorted(sessions), actions


def interval_bars(index, symbol, start, end, as_of=None):
    """Return a contiguous half-open interval or None. Never skip a missing bar."""
    result = []
    while start < end:
        item = index.get((symbol, start))
        if item is None or (as_of and (item.available_at > as_of or item.bar_end > as_of)):
            return None
        result.append(item)
        start += STEP
    return result


def rank_scan(index, members, actions, previous, cutoff, symbols=OCTOBER_STOCKS, failed_quality=frozenset(),
              unusable_sessions=frozenset()):
    as_of = cutoff + LAG
    ranked, coverage = [], {}
    for symbol in symbols:
        if symbol in failed_quality:
            coverage[symbol] = "unverified_price_basis"
            continue
        active = [m for m in members if m.symbol == symbol and m.effective_from <= as_of
                  and (m.effective_to is None or as_of < m.effective_to) and m.available_at <= as_of]
        newest_time = max((m.available_at for m in active), default=None)
        newest = [m for m in active if m.available_at == newest_time]
        if len({m.status for m in newest}) > 1:
            raise ValueError(f"Ambiguous dated eligibility for {symbol} at {as_of}")
        if not newest or newest[0].status != "eligible":
            coverage[symbol] = "eligibility_" + (newest[0].status if newest else "unknown")
            continue
        if any(sym == symbol and ex == cutoff.date() and known < ex for sym, ex, known, _ in actions):
            coverage[symbol] = "known_ex_date"
            continue
        if (symbol, previous) in unusable_sessions or (symbol, cutoff.date()) in unusable_sessions:
            coverage[symbol] = "nonregular_stock_session_or_reference"
            continue
        prior = interval_bars(index, symbol, datetime.combine(previous, time(9, 15), IST),
                              datetime.combine(previous, time(15, 30), IST), as_of)
        current = interval_bars(index, symbol, cutoff.replace(hour=9, minute=15), cutoff, as_of)
        if prior is None or current is None:
            coverage[symbol] = "missing_or_late_bars"
            continue
        high, low = max(b.high for b in prior), min(b.low for b in prior)
        setup = chart_setup(high, low, [b.close for b in current])
        if setup is None:
            coverage[symbol] = "outside_rule"
            continue
        coverage[symbol] = "qualified"
        ranked.append({**setup, "symbol": symbol, "source": current[-1].source, "close": current[-1].close,
                       "previous_high": high, "previous_low": low, "previous_session": previous.isoformat(),
                       "eligibility_source": newest[0].source, "last_available_at": current[-1].available_at.isoformat()})
    ranked.sort(key=chart_priority)
    baseline = sorted(ranked, key=lambda r: (r["distance_fraction"], r["symbol"]))
    return {"as_of": as_of.isoformat(), "bar_end": cutoff.isoformat(), "coverage": coverage,
            "ranked": ranked, "distance_order": [r["symbol"] for r in baseline]}


def review_window(cutoff):
    """Allow one five-minute bar for manual review, then observe the next six."""
    return cutoff + STEP, cutoff + 7 * STEP


def level_revisited(index, symbol, level, first, end):
    future = interval_bars(index, symbol, first, end)
    return None if future is None else any(bar.low <= level <= bar.high for bar in future)


def score_scans(scans, index):
    """Attach future labels only after every blind shortlist has been constructed."""
    outcomes, totals = [], {method: {"reviewed": 0, "visited": 0, "unknown": 0}
                            for method in ("indicators", "distance_only")}
    changed = 0
    for scan in scans:
        if not scan["ranked"]:
            continue
        cutoff = datetime.fromisoformat(scan["bar_end"])
        first, end = review_window(cutoff)
        picks = {r["symbol"]: r for r in scan["ranked"]}
        picks_by_method = {"indicators": scan["ranked"][0]["symbol"], "distance_only": scan["distance_order"][0]}
        changed += len(set(picks_by_method.values())) > 1
        entry = {"as_of": scan["as_of"], "window_start": first.isoformat(), "window_end": end.isoformat()}
        for method, symbol in picks_by_method.items():
            visited = level_revisited(index, symbol, picks[symbol]["level"], first, end)
            entry[method] = {"symbol": symbol, "level_visited": visited}
            totals[method]["reviewed"] += 1
            if visited is None:
                totals[method]["unknown"] += 1
            elif visited:
                totals[method]["visited"] += 1
        outcomes.append(entry)
    return outcomes, {"scan_count": len(scans), "scans_with_candidates": len(outcomes),
                      "different_first_picks": changed, "by_method": totals}


def build_blind_trial(directory, cohort, *, inputs=None, scan_times=None, cohort_spec=None,
                      unusable_sessions=frozenset()):
    bars, members, sessions, actions = read_inputs(directory) if inputs is None else inputs
    if scan_times is None:
        scan_times = tuple(time(hour) for hour in (11, 12, 13, 14))
    symbols, start, end = COHORTS[cohort] if cohort_spec is None else cohort_spec
    provenance = json.loads((directory / "market_provenance.json").read_text(encoding="utf-8"))
    hashes = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in INPUT_FILES}
    if hashes["market_bars.csv"] != provenance["sha256_bars"]:
        raise ValueError("Price file differs from the file checked against the exchange.")
    check = provenance["pre_holdout_quality_check"]
    if date.fromisoformat(check["date"]) >= start:
        raise ValueError("Price quality check must precede the evaluation period.")
    failed_quality = set()
    for symbol in symbols:
        comparison = check["symbols"].get(symbol)
        if not comparison or any(float(comparison["differences"][field]) != 0 for field in ("open", "high", "low")):
            failed_quality.add(symbol)
    index = {(b.symbol, b.bar_start): b for b in bars}
    scans, skips = [], {}
    for i, (day, kind) in enumerate(sessions):
        if not start <= day <= end:
            continue
        if kind != "regular" or i == 0 or sessions[i - 1][1] != "regular":
            skips[day.isoformat()] = "special_session_or_no_preceding_regular_session"
            continue
        for stop in scan_times:
            cutoff = datetime.combine(day, stop, IST)
            scans.append(rank_scan(index, members, actions, sessions[i - 1][0], cutoff, symbols, failed_quality,
                                   unusable_sessions))
    if not scans:
        raise ValueError("No scannable holdout sessions in the supplied calendar.")
    scan_bytes = json.dumps(scans, sort_keys=True, allow_nan=False).encode()
    report = {"mode": "retrospective_archive_replay", "rule_version": VERSION,
              "availability": "Uses recorded availability if supplied; otherwise assumes bar end plus one minute.",
              "cohort": cohort, "symbols": symbols, "evaluation_start": start.isoformat(), "evaluation_end": end.isoformat(),
              "input_sha256": hashes, "archive_revision": provenance["revision"],
              "price_basis_check": {"date": check["date"], "source": check["official_source"],
                                    "excluded_symbols": sorted(failed_quality)},
              "scan_sha256": hashlib.sha256(scan_bytes).hexdigest(),
              "sources": sorted({b.source for b in bars}), "excluded_sessions": skips, "scans": scans}
    return report, index


def trial(directory, blind=False, cohort="october"):
    report, index = build_blind_trial(directory, cohort)
    if not blind:
        outcomes, summary = score_scans(report["scans"], index)
        summary["coverage"] = dict(Counter(state for scan in report["scans"] for state in scan["coverage"].values()))
        report.update(outcomes=outcomes, summary=summary)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--cohort", choices=COHORTS, default="october")
    parser.add_argument("--blind", action="store_true", help="Output the frozen scans without calculating outcomes")
    args = parser.parse_args()
    try:
        print(json.dumps(trial(args.directory, blind=args.blind, cohort=args.cohort), indent=2, allow_nan=False))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
