"""Compare stock-chart review methods at fixed, point-in-time archive stops."""

import hashlib
import json
from datetime import datetime, time
from statistics import mean, median

from .chart_context import CONTEXT_VERSION, timeframe_context
from .chart_trial import COHORTS, INPUT_FILES, LAG, STEP, VERSION, build_blind_trial, interval_bars, read_inputs, review_window
from .loader import parse_timestamp
from .relative_moves import (MIN_PEERS, RETURN_BARS, RULE_VERSION, THRESHOLD_PP, close_return_pct,
                             large_peer_moves, peer_rankings)


LEVELS = "levels"
OVERREACTION = "overreaction"
RULE_VERSIONS = {LEVELS: VERSION, OVERREACTION: RULE_VERSION}
SHORTLIST_SIZE = 5
HOURLY_PROTOCOL = {
    "version": "paired-cash-archive-v1",
    "context_version": CONTEXT_VERSION,
    "rule_versions": RULE_VERSIONS,
    "minimum_relative_move_pp": str(THRESHOLD_PP),
    "minimum_other_peers": MIN_PEERS,
    "return_bars": RETURN_BARS,
    "shortlist_size": SHORTLIST_SIZE,
    "peer_basis": "Equal-weight mean of the other eligible, price-checked cohort stocks at the scan.",
    "outcome": "First-ranked stock, one five-minute bar for review and six holding bars, open to close.",
}
FIVE_MINUTE_STOPS = tuple(time(minute // 60, minute % 60)
                          for minute in range(10 * 60 + 55, 15 * 60 + 30 + 1, 5))
FIVE_MINUTE_PROTOCOL = {**HOURLY_PROTOCOL, "version": "paired-cash-archive-v2",
                        "cadence": "Every five minutes from 10:55 through 15:30 IST, including the final close.",
                        "bar_end_times": [stop.isoformat(timespec="minutes") for stop in FIVE_MINUTE_STOPS],
                        "scan_delay_seconds": int(LAG.total_seconds())}
PROTOCOL = {**FIVE_MINUTE_PROTOCOL, "version": "paired-cash-archive-v3",
            "outliers": "Five largest absolute peer gaps at or above the fixed threshold, independent of level."}
PROTOCOLS = {"hourly": HOURLY_PROTOCOL, "5minute_v2": FIVE_MINUTE_PROTOCOL, "5minute": PROTOCOL}


def fingerprint_for(cohort, hashes, cadence="5minute"):
    symbols, start, end = COHORTS[cohort]
    spec = {"protocol": PROTOCOLS[cadence], "cohort": cohort, "symbols": symbols,
            "start": start.isoformat(), "end": end.isoformat(), "inputs": hashes}
    packed = json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(packed).hexdigest()


def trial_fingerprint(directory, cohort, cadence="5minute"):
    """Content-address the raw candles, eligibility, exclusions, provenance and rule versions."""
    hashes = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in INPUT_FILES}
    return fingerprint_for(cohort, hashes, cadence)


def stock_returns(scan, index):
    cutoff, as_of = parse_timestamp(scan["bar_end"]), parse_timestamp(scan["as_of"])
    # Seven consecutive closes span six complete five-minute intervals.
    start = cutoff - (RETURN_BARS + 1) * STEP
    if start < cutoff.replace(hour=9, minute=15, second=0, microsecond=0):
        return {}, {}
    returns, receipts = {}, {}
    for symbol, state in scan["coverage"].items():
        if state not in {"qualified", "outside_rule"}:
            continue
        bars = interval_bars(index, symbol, start, cutoff, as_of)
        if bars:
            returns[symbol] = close_return_pct(bars[0].close, bars[-1].close)
            receipts[symbol] = max(b.available_at for b in bars).isoformat()
    return returns, receipts


def level_detail(index, symbol, cutoff, as_of, sessions, level_setups):
    if symbol in level_setups:
        return f"The level screen found an approach to {level_setups[symbol]['direction']}."
    prior_days = [day for day, kind in sessions if kind == "regular" and day < cutoff.date()]
    if prior_days:
        start = datetime.combine(max(prior_days), time(9, 15), cutoff.tzinfo)
        previous = interval_bars(index, symbol, start, start.replace(hour=15, minute=30), as_of)
        last = interval_bars(index, symbol, cutoff - STEP, cutoff, as_of)
        if previous and last:
            high, low = max(b.high for b in previous), min(b.low for b in previous)
            close = last[0].close
            if close > high:
                return f"Closed at ₹{close:,.2f}, above the previous session’s high of ₹{high:,.2f}."
            if close < low:
                return f"Closed at ₹{close:,.2f}, below the previous session’s low of ₹{low:,.2f}."
    return "The price did not qualify under the prior-session level rule."


def blind_scan(scan, index, sessions, actions, *, include_outliers=True):
    """Ranks, charts and timeframe context share the same historical observation cutoff."""
    cutoff, as_of = parse_timestamp(scan["bar_end"]), parse_timestamp(scan["as_of"])
    returns, receipts = stock_returns(scan, index)
    rows = []
    for original in scan["ranked"]:
        support = original["direction"] == "support"
        reasons = [
            f"Price approached the previous session’s {original['direction']}. "
            f"The close was {100 * original['distance_fraction']:.1f}% of that session’s range from the level.",
            f"The {'lower' if support else 'upper'} Bollinger Band was "
            f"{'reached' if original['bb_confirmed'] else 'not reached'}. RSI was {original['rsi']:.1f}.",
        ]
        rows.append({**original, "reasons": reasons})
    levels, relative = peer_rankings(rows, returns)
    ranked = {method: [{**item, "rank": n} for n, item in enumerate(items[:SHORTLIST_SIZE], start=1)]
              for method, items in ((LEVELS, levels), (OVERREACTION, relative))}
    charts, context = {}, {}
    for method in ranked:
        for item in ranked[method]:
            symbol = item["symbol"]
            if symbol not in charts:
                bars = interval_bars(index, symbol, cutoff.replace(hour=9, minute=15), cutoff, as_of)
                if bars is None:
                    raise ValueError("Cannot verify a ranked chart at its frozen cutoff.")
                charts[symbol] = [{"bar_end": b.bar_end.isoformat(), "available_at": b.available_at.isoformat(),
                                   "open": b.open, "high": b.high, "low": b.low, "close": b.close} for b in bars]
                context[symbol] = timeframe_context(index, symbol, sessions, as_of, actions)
            item["timeframes"] = context[symbol]
    peer_inputs = {s: {"return_pct": float(r), "available_at": receipts[s]} for s, r in returns.items()}
    result = {"as_of": scan["as_of"], "bar_end": scan["bar_end"], "coverage": scan["coverage"],
              "ranked": ranked, "charts": charts, "peer_inputs": peer_inputs}
    if include_outliers:
        level_setups = {item["symbol"]: item for item in levels}
        outliers = large_peer_moves(returns, SHORTLIST_SIZE)
        for row in outliers:
            symbol = row["symbol"]
            row.update(level_state=scan["coverage"][symbol],
                       level_detail=level_detail(index, symbol, cutoff, as_of, sessions, level_setups))
        result["outliers"] = outliers
    return result


def top_pick_outcome(ranked, index, start, end, known_by):
    if not ranked:
        return None
    candidate = ranked[0]
    symbol = candidate["symbol"]
    outcome = {"symbol": symbol, "level_visited": None, "signed_move_pct": None, "available_at": None}
    if start.date() != end.date() or end.time() > time(15, 30):
        return outcome
    bars = interval_bars(index, symbol, start, end, known_by)
    if bars is None:
        return outcome
    direction = 1 if candidate["direction"] == "support" else -1
    change = 100 * (bars[-1].close - bars[0].open) / bars[0].open
    outcome.update(level_visited=any(b.low <= candidate["level"] <= b.high for b in bars),
                   signed_move_pct=direction * change, available_at=max(b.available_at for b in bars).isoformat())
    return outcome


def evaluate(scans, index, *, include_distinct=True):
    """Attach outcomes after freezing the scans. This is retrospective stock-price evidence."""
    outcomes = []
    for scan in scans:
        start, end = review_window(parse_timestamp(scan["bar_end"]))
        known_by = end + LAG
        entry = {"as_of": scan["as_of"], "window_start": start.isoformat(),
                 "window_end": end.isoformat(), "outcome_as_of": known_by.isoformat()}
        for method in RULE_VERSIONS:
            entry[method] = top_pick_outcome(scan["ranked"][method], index, start, end, known_by)
        outcomes.append(entry)

    summary = {}
    for method in RULE_VERSIONS:
        selected = [entry[method] for entry in outcomes if entry[method] is not None]
        scored = [item for item in selected if item["signed_move_pct"] is not None]
        changes = [item["signed_move_pct"] for item in scored]
        summary[method] = {
            "scans": len(scans), "signals": len(selected), "scored": len(scored),
            "level_visits": sum(item["level_visited"] for item in scored),
            "mean_signed_move_pct": mean(changes) if changes else None,
            "median_signed_move_pct": median(changes) if changes else None,
            "unknown": len(selected) - len(scored),
        }
        if include_distinct:
            symbol_days = {(entry["as_of"][:10], entry[method]["symbol"])
                           for entry in outcomes if entry[method] is not None}
            summary[method]["distinct_symbol_sessions"] = len(symbol_days)
    paired = [entry for entry in outcomes if entry[LEVELS] and entry[OVERREACTION]]
    paired_scored = [entry for entry in paired if all(entry[m]["signed_move_pct"] is not None for m in RULE_VERSIONS)]
    same = sum(entry[LEVELS]["symbol"] == entry[OVERREACTION]["symbol"] for entry in paired)
    paired_summary = {
        "paired_signals": len(paired), "same_first": same, "different_first": len(paired) - same,
        "paired_scored": len(paired_scored),
        "mean_signed_move_pct": {m: mean(entry[m]["signed_move_pct"] for entry in paired_scored)
                                 if paired_scored else None for m in RULE_VERSIONS},
    }
    return outcomes, summary, paired_summary


def build_strategy_trial(directory, cohort, cadence="5minute"):
    expected = trial_fingerprint(directory, cohort, cadence)
    inputs = read_inputs(directory)
    stops = None if cadence == "hourly" else FIVE_MINUTE_STOPS
    blind, index = build_blind_trial(directory, cohort, inputs=inputs, scan_times=stops)
    if fingerprint_for(cohort, blind["input_sha256"], cadence) != expected:
        raise ValueError("Archive inputs changed during the strategy trial.")
    _, _, sessions, actions = inputs
    scans = [blind_scan(scan, index, sessions, actions, include_outliers=cadence == "5minute")
             for scan in blind["scans"]]
    outcomes, summary, paired_summary = evaluate(scans, index, include_distinct=cadence != "hourly")
    metadata = {field: blind[field] for field in ("mode", "cohort", "symbols", "evaluation_start", "evaluation_end",
                "sources", "input_sha256", "archive_revision", "price_basis_check", "excluded_sessions", "availability")}
    return {**metadata, "fingerprint": expected, "rule_versions": RULE_VERSIONS, "protocol": PROTOCOLS[cadence],
            "strategies": {LEVELS: "Support and resistance", OVERREACTION: "Peer-relative overreaction screen"},
            "scans": scans, "outcomes": outcomes, "summary": summary, "paired_summary": paired_summary}
