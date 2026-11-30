"""Frozen same-time, equal-session evaluation of the desk's underlying-chart shortlists."""

import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, time
from decimal import Decimal
from fractions import Fraction
from statistics import mean

from .chart_trial import LAG, interval_bars, review_window
from .loader import IST, parse_timestamp
from .relative_moves import large_peer_moves, peer_rankings
from .strategy_trial import FIVE_MINUTE_STOPS, LEVELS, OVERREACTION, SHORTLIST_SIZE, stock_returns

METHODS = (LEVELS, OVERREACTION)
PRIMARY_STOPS = FIVE_MINUTE_STOPS[:49:6]
VISIT_KEYS = ("selected_visit_pct", "control_visit_pct", "visit_difference_pp")
MOVE_KEYS = ("selected_signed_move_pct", "control_signed_move_pct", "signed_move_difference_pp")
RANK_KEYS = ("indicator_visit_pct", "distance_visit_pct", "visit_difference_pp")
SCANNABLE = {"qualified", "outside_rule"}


def nearest_target(previous_low, previous_high, close):
    price, low, high = (Decimal(str(x)) for x in (close, previous_low, previous_high))
    if abs(price - low) <= abs(price - high):
        return {"level": previous_low, "direction": "support"}
    return {"level": previous_high, "direction": "resistance"}


def freeze_scan(scan, index, previous_day):
    cutoff = parse_timestamp(scan["bar_end"]).astimezone(IST)
    as_of = parse_timestamp(scan["as_of"]).astimezone(IST)
    if as_of != cutoff + LAG or cutoff.time() not in FIVE_MINUTE_STOPS:
        raise ValueError("Unexpected archive scan time or observation delay.")
    previous_start = datetime.combine(previous_day, time(9, 15), IST)
    current_start = cutoff.replace(hour=9, minute=15)
    targets = {}
    for symbol, state in scan["coverage"].items():
        if state not in SCANNABLE:
            continue
        previous = interval_bars(index, symbol, previous_start, previous_start.replace(hour=15, minute=30), as_of)
        current = interval_bars(index, symbol, current_start, cutoff, as_of)
        if not previous or not current:
            raise ValueError(f"Cannot reproduce the frozen target for {symbol} at {as_of}.")
        targets[symbol] = nearest_target(min(b.low for b in previous), max(b.high for b in previous),
                                         current[-1].close)
    returns, _ = stock_returns(scan, index)
    if targets.keys() != returns.keys():
        raise ValueError("Scannable charts and time-aligned peer inputs differ.")
    levels, relative = peer_rankings(scan["ranked"], returns)
    for row in levels:
        if targets.get(row["symbol"]) != {"level": row["level"], "direction": row["direction"]}:
            raise ValueError("A qualifying chart disagrees with its independently frozen level.")
    qualifiers = {LEVELS: [row["symbol"] for row in levels],
                  OVERREACTION: [row["symbol"] for row in relative],
                  "raw_outliers": [row["symbol"] for row in large_peer_moves(returns, len(returns))]}
    if set(qualifiers[LEVELS]) != {s for s, state in scan["coverage"].items() if state == "qualified"}:
        raise ValueError("Qualified coverage differs from the frozen ranking.")
    if set(qualifiers[LEVELS]) != set(scan["distance_order"]):
        raise ValueError("The distance comparator must rank the same qualifying charts.")
    return {"as_of": as_of.isoformat(), "bar_end": cutoff.isoformat(), "coverage": dict(scan["coverage"]),
            "targets": targets, "picks": {m: qualifiers[m][:SHORTLIST_SIZE] for m in METHODS},
            "distance_order": scan["distance_order"][:SHORTLIST_SIZE],
            "raw_outliers": qualifiers["raw_outliers"][:SHORTLIST_SIZE], "qualifiers": qualifiers}


def freeze_shortlist(blind, index, sessions):
    """Freeze every candidate, control level and ordering before reading any outcome windows."""
    previous = {today: yesterday for (yesterday, prior_kind), (today, kind) in zip(sessions, sessions[1:])
                if prior_kind == kind == "regular"}
    frozen, scheduled = [], defaultdict(list)
    last_cutoff = None
    for scan in blind["scans"]:
        cutoff = parse_timestamp(scan["bar_end"]).astimezone(IST)
        if cutoff.date() not in previous or (last_cutoff and cutoff <= last_cutoff):
            raise ValueError("Repeated, out-of-order or unverified scan date.")
        scheduled[cutoff.date()].append(cutoff.time())
        frozen.append(freeze_scan(scan, index, previous[cutoff.date()]))
        last_cutoff = cutoff
    if not scheduled or any(tuple(stops) != FIVE_MINUTE_STOPS for stops in scheduled.values()):
        raise ValueError("Expected the complete five-minute grid for every evaluation date.")
    return frozen


def blind_digest(frozen):
    payload = json.dumps(frozen, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def stock_outcomes(scan, index):
    cutoff = parse_timestamp(scan["bar_end"]).astimezone(IST)
    start, end = review_window(cutoff)
    if end.date() != cutoff.date() or end.time() > time(15, 30):
        raise ValueError("Primary outcome window ends outside the session.")
    outcomes = {}
    for symbol, target in scan["targets"].items():
        bars = interval_bars(index, symbol, start, end, end + LAG)
        if bars is not None:
            visit = any(b.low <= target["level"] <= b.high for b in bars)
            change = 100 * (bars[-1].close - bars[0].open) / bars[0].open
            outcomes[symbol] = {"visit": visit, "return_pct": change}
    return outcomes


def visit_rate(names, outcomes):
    return Fraction(100 * sum(outcomes[s]["visit"] for s in names), len(names))


def compare_pool(scan, method, outcomes):
    picks = scan["picks"][method]
    controls = sorted(set(scan["targets"]).difference(picks))
    row = {"picks": picks, "controls": controls}
    if not picks:
        return {**row, "status": "abstention"}
    if not controls:
        return {**row, "status": "no_controls"}
    if set(scan["targets"]).difference(outcomes):
        return {**row, "status": "incomplete_outcomes"}
    selected_visits, control_visits = visit_rate(picks, outcomes), visit_rate(controls, outcomes)
    signs = [1 if scan["targets"][s]["direction"] == "support" else -1 for s in picks]
    selected_move = mean(sign * outcomes[s]["return_pct"] for sign, s in zip(signs, picks))
    # Every pick gets its own sign applied to the same unselected cash-return basket.
    control_move = mean(signs) * mean(outcomes[s]["return_pct"] for s in controls)
    return {**row, "status": "paired", "selected_visit_pct": selected_visits,
            "control_visit_pct": control_visits, "visit_difference_pp": selected_visits - control_visits,
            "selected_signed_move_pct": selected_move, "control_signed_move_pct": control_move,
            "signed_move_difference_pp": selected_move - control_move}


def compare_order(scan, outcomes, k):
    indicator, distance = scan["picks"][LEVELS][:k], scan["distance_order"][:k]
    changed = set(indicator) != set(distance)
    names = set(indicator).union(distance)
    if not names:
        return {"status": "abstention", "changed": False}
    if names.difference(outcomes):
        return {"status": "incomplete_outcomes", "changed": changed}
    first, second = visit_rate(indicator, outcomes), visit_rate(distance, outcomes)
    return {"status": "paired", "changed": changed, "indicator_visit_pct": first,
            "distance_visit_pct": second, "visit_difference_pp": first - second}


def grouped_metrics(rows_by_day, fields, differences):
    sessions = [{key: mean(row[key] for row in rows) for key in fields}
                for rows in rows_by_day.values() if rows]
    values = {key: float(mean(day[key] for day in sessions)) if sessions else None for key in fields}
    sensitivity = {}
    for key in differences:
        day_values = [day[key] for day in sessions]
        count = len(day_values)
        omissions = []
        if count > 1:
            total = sum(day_values)
            omissions = [(total - day) / (count - 1) for day in day_values]
        # Visit rates are exact fractions. Treat machine roundoff on cash returns as a tie.
        epsilon = 1e-12 if key == "signed_move_difference_pp" else 0
        positive, negative = sum(v > epsilon for v in day_values), sum(v < -epsilon for v in day_values)
        sensitivity[key] = {"positive_days": positive, "tied_days": count - positive - negative,
                            "negative_days": negative, "leave_one_out_min": float(min(omissions)) if omissions else None,
                            "leave_one_out_max": float(max(omissions)) if omissions else None}
    return {**values, "contributing_days": len(sessions), "sensitivity": sensitivity}


def summarize_primary(rows_by_day):
    rows = [r for rs in rows_by_day.values() for r in rs]
    known = {day: [r for r in rs if r["status"] == "paired"] for day, rs in rows_by_day.items()}
    counts = Counter(r["status"] for r in rows)
    selected = {(day, s) for day, rs in rows_by_day.items() for r in rs for s in r["picks"]}
    stocks = sorted({s for _, s in selected})
    paired = [r for rs in known.values() for r in rs]
    return {"scans": len(rows), "candidate_scans": len(rows) - counts["abstention"],
            "paired_scans": counts["paired"], "abstentions": counts["abstention"],
            "no_controls": counts["no_controls"], "incomplete_outcomes": counts["incomplete_outcomes"],
            "selected_charts": sum(len(r["picks"]) for r in rows),
            "paired_selected_charts": sum(len(r["picks"]) for r in paired),
            "paired_control_charts": sum(len(r["controls"]) for r in paired),
            "distinct_selected_stocks": len(stocks), "selected_symbols": stocks, "distinct_stock_days": len(selected),
            **grouped_metrics(known, VISIT_KEYS + MOVE_KEYS, ("visit_difference_pp", "signed_move_difference_pp"))}


def summarize_ranking(rows_by_day):
    rows = [r for rs in rows_by_day.values() for r in rs]
    compared = {}
    for name in ("all", "changed"):
        known = {day: [r for r in rs if r["status"] == "paired" and (name == "all" or r["changed"])]
                 for day, rs in rows_by_day.items()}
        compared[name] = {"known_scans": sum(len(rs) for rs in known.values()),
                          **grouped_metrics(known, RANK_KEYS, ("visit_difference_pp",))}
    return {"scans": len(rows), "candidate_scans": sum(r["status"] != "abstention" for r in rows),
            "changed_scans": sum(r["changed"] for r in rows), "known_scans": compared["all"]["known_scans"],
            "changed_known_scans": compared["changed"]["known_scans"],
            "incomplete_outcomes": sum(r["status"] == "incomplete_outcomes" for r in rows), **compared}


def coverage(scans):
    by_symbol, total = defaultdict(Counter), Counter()
    for scan in scans:
        for symbol, state in scan["coverage"].items():
            by_symbol[symbol][state] += 1
            total[state] += 1
    return {"scans": len(scans), "states": dict(total),
            "scannable_chart_observations": sum(total[state] for state in SCANNABLE),
            "by_symbol": {s: dict(states) for s, states in sorted(by_symbol.items())}}


def cadence(scans, method):
    seen, qualified, previous = set(), set(), set()
    appearances = repeats = nonempty = 0
    previous_day = None
    for scan in scans:
        day = scan["as_of"][:10]
        symbols = set(scan["raw_outliers"] if method == "raw_outliers" else scan["picks"][method])
        appearances += len(symbols)
        nonempty += bool(symbols)
        if day == previous_day:
            repeats += len(previous & symbols)
        seen.update((day, s) for s in symbols)
        qualified.update((day, s) for s in scan["qualifiers"][method])
        previous_day, previous = day, symbols
    stocks = sorted({s for _, s in seen})
    return {"scans": len(scans), "nonempty_scans": nonempty, "chart_appearances": appearances,
            "distinct_stocks": len(stocks), "selected_symbols": stocks, "distinct_stock_days": len(seen),
            "qualifying_stock_days_before_cap": len(qualified), "distinct_dates": len({day for day, _ in seen}),
            "consecutive_repeat_appearances": repeats}


def score_frozen_shortlist(frozen, index):
    """Outcome reads start only after the full retrospective blind record has been frozen."""
    by_day = defaultdict(list)
    primary = {m: defaultdict(list) for m in METHODS}
    ranking = {size: defaultdict(list) for size in ("top_one", "top_five")}
    for scan in frozen:
        cutoff = parse_timestamp(scan["bar_end"]).astimezone(IST)
        day = cutoff.date().isoformat()
        by_day[day].append(scan)
        if cutoff.time() not in PRIMARY_STOPS:
            continue
        outcomes = stock_outcomes(scan, index)
        for method in METHODS:
            primary[method][day].append(compare_pool(scan, method, outcomes))
        for label, k in (("top_one", 1), ("top_five", SHORTLIST_SIZE)):
            ranking[label][day].append(compare_order(scan, outcomes, k))

    def summarize(scans, days):
        return {"coverage": coverage(scans), "cadence": {m: cadence(scans, m) for m in (*METHODS, "raw_outliers")},
                "primary": {m: summarize_primary({d: rows[d] for d in days}) for m, rows in primary.items()},
                "ranking": {k: summarize_ranking({d: rows[d] for d in days}) for k, rows in ranking.items()}}

    return {"blind_sha256": blind_digest(frozen), **summarize(frozen, list(by_day)),
            "days": {d: summarize(scans, [d]) for d, scans in by_day.items()}}


def evaluate_shortlist(blind, index, sessions):
    return score_frozen_shortlist(freeze_shortlist(blind, index, sessions), index)
