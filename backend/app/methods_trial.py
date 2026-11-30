"""Point-in-time cash-chart research. Freeze the review ledger before scoring any outcomes."""

from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction
from statistics import mean

from .chart_context import CLOSE, OPEN
from .chart_trial import interval_bars
from .loader import IST, parse_timestamp
from .shortlist_test import PRIMARY_STOPS, blind_digest, freeze_shortlist, grouped_metrics, stock_outcomes
from .strategy_trial import LEVELS, SHORTLIST_SIZE

MATCHED = "matched"
HOURLY = "hourly"
OPENING = "opening_range"
METHODS = (LEVELS, MATCHED, HOURLY, OPENING)
COMPARISONS = (MATCHED, HOURLY, OPENING)
CALIPER = Fraction(1, 20)
COSTS_BPS = (0, 5, 10)


def distance_fraction(low, high, level, close):
    """Prices as printed in the source file preserve exact ties and caliper boundaries."""
    width = Fraction(str(high)) - Fraction(str(low))
    if width <= 0:
        return None
    return abs(Fraction(str(close)) - Fraction(str(level))) / width


def features_at(index, symbol, day, previous, cutoff, as_of, target):
    start = datetime.combine(day, OPEN, IST)
    prior = interval_bars(index, symbol, datetime.combine(previous, OPEN, IST),
                          datetime.combine(previous, CLOSE, IST), as_of)
    bars = interval_bars(index, symbol, start, cutoff, as_of)
    if not prior or not bars or len(bars) < 12:
        raise ValueError(f"Incomplete as-of feature data for {symbol} at {as_of}.")
    low, high = min(b.low for b in prior), max(b.high for b in prior)
    opening_low, opening_high = min(b.low for b in bars[:3]), max(b.high for b in bars[:3])
    last, prev_close = bars[-1], bars[-2].close
    hour_end = (len(bars) // 12) * 12
    hour_open, hour_close = bars[hour_end - 12], bars[hour_end - 1]
    return {"prior_low": low, "prior_high": high, "level": target["level"], "side": target["direction"],
            "close": last.close, "previous_close": prev_close,
            "hour_start": hour_open.bar_start.isoformat(), "hour_end": hour_close.bar_end.isoformat(),
            "hour_open": hour_open.open, "hour_close": hour_close.close,
            "opening_high": opening_high, "opening_low": opening_low,
            "last_input_available_at": max(b.available_at for b in (*prior, *bars)).isoformat(),
            "source": last.source}


def match_controls(base, features, coverage):
    distances = {}
    controls = set()
    for symbol, f in features.items():
        low, high, close = f["prior_low"], f["prior_high"], f["close"]
        gap = distance_fraction(low, high, f["level"], close)
        if gap is None or not low <= close <= high or gap > Fraction(1, 4):
            continue
        distances[symbol] = gap
        away_or_flat = close >= f["previous_close"] if f["side"] == "support" else close <= f["previous_close"]
        if coverage[symbol] == "outside_rule" and away_or_flat:
            controls.add(symbol)
    pairs = []
    for pick in base:
        if pick not in distances:
            raise ValueError("Original level pick falls outside its frozen distance range.")
        available = [(abs(distances[s] - distances[pick]), s) for s in controls
                     if features[s]["side"] == features[pick]["side"]]
        if not available:
            continue
        gap, symbol = min(available)
        if gap <= CALIPER:
            pairs.append({"pick": pick, "control": symbol, "distance_gap": float(gap)})
            controls.remove(symbol)
    return pairs


def opening_signals(features):
    candidates = []
    for symbol, f in features.items():
        close, prev = f["close"], f["previous_close"]
        high, low = f["opening_high"], f["opening_low"]
        if close > high and close > prev:
            sign, boundary = 1, high
        elif close < low and close < prev:
            sign, boundary = -1, low
        else:
            continue
        gap = distance_fraction(low, high, boundary, close)
        if gap is not None:
            candidates.append((-gap, symbol, sign))
    ordered = sorted(candidates)[:SHORTLIST_SIZE]
    return [s for _, s, _ in ordered], {s: sign for _, s, sign in ordered}


def freeze_methods(blind, index, sessions):
    """Validate the full existing scan grid. Freeze the nine predeclared opportunities per day."""
    previous = {current[0]: prior[0] for prior, current in zip(sessions, sessions[1:])}
    result = []
    for scan in freeze_shortlist(blind, index, sessions):
        cutoff, as_of = parse_timestamp(scan["bar_end"]), parse_timestamp(scan["as_of"])
        if cutoff.time() not in PRIMARY_STOPS:
            continue
        day = cutoff.date()
        features = {s: features_at(index, s, day, previous[day], cutoff, as_of, t)
                    for s, t in scan["targets"].items()}
        base = scan["picks"][LEVELS]
        matches = match_controls(base, features, scan["coverage"])
        aligned = []
        for symbol in scan["qualifiers"][LEVELS]:
            f = features[symbol]
            move = f["hour_close"] - f["hour_open"]
            if (move > 0 and f["side"] == "support") or (move < 0 and f["side"] == "resistance"):
                aligned.append(symbol)
        opening, opening_signs = opening_signals(features)
        row = {"as_of": scan["as_of"], "bar_end": scan["bar_end"], "coverage": scan["coverage"],
               "targets": scan["targets"], "features": features, "matches": matches,
               "opening_signs": opening_signs, "picks": {LEVELS: base, MATCHED: [p["pick"] for p in matches],
                                                         HOURLY: aligned[:SHORTLIST_SIZE], OPENING: opening}}
        row["controls"] = {m: [[s, sign] for s, sign in control_exposures(row, m)] for m in COMPARISONS}
        result.append(row)
    return result


def sign_for(scan, symbol, method):
    if method == OPENING:
        return scan["opening_signs"][symbol]
    return 1 if scan["targets"][symbol]["direction"] == "support" else -1


def chart_metrics(exposures, outcomes, include_visit):
    """An exposure is a (symbol, direction) pair. Direction-matched peers may appear more than once."""
    changes = [sign * outcomes[s]["return_pct"] for s, sign in exposures]
    wins = sum(x > 0 for x in changes)
    losses = sum(x < 0 for x in changes)
    n = len(changes)
    return {"wins": wins, "flats": n - wins - losses, "losses": losses, "charts": n,
            "favorable_pct": Fraction(100 * wins, n), "gross_pct": mean(changes),
            "revisit_pct": Fraction(100 * sum(outcomes[s]["visit"] for s, _ in exposures), n)
            if include_visit else None}


def control_exposures(scan, method):
    picks = scan["picks"][method]
    if method == MATCHED:
        return [(p["control"], sign_for(scan, p["pick"], MATCHED)) for p in scan["matches"]]
    if method == HOURLY:
        return [(s, sign_for(scan, s, LEVELS)) for s in scan["picks"][LEVELS]]
    peers = sorted(set(scan["targets"]) - set(picks))
    return [(s, sign_for(scan, selected, OPENING)) for selected in picks for s in peers]


def compare_scan(scan, method, outcomes):
    names = scan["picks"][method]
    exposures = [(s, sign_for(scan, s, method)) for s in names]
    base_row = {"as_of": scan["as_of"], "picks": names, "base_pick_count": len(scan["picks"][LEVELS])}
    selected_status = "scored" if names else "abstention"
    if any(s not in outcomes for s in names):
        selected_status = "incomplete_outcomes"
    if method == MATCHED and not names and scan["picks"][LEVELS]:
        selected_status = "unmatched"
    controls = scan["controls"][method] if method in COMPARISONS and names else []
    control_names = {s for s, _ in controls}
    paired_status = selected_status
    if selected_status == "scored" and method in COMPARISONS:
        if not controls:
            paired_status = "no_controls"
        elif control_names.difference(outcomes):
            paired_status = "incomplete_outcomes"
    # Matched cases are a paired experiment throughout; a missing match outcome removes the whole scan.
    if method == MATCHED:
        selected_status = paired_status
    row = {**base_row, "status": selected_status, "comparison_status": paired_status,
           "control_count": len(control_names), "shared_count": len(set(names) & control_names)}
    if selected_status == "scored":
        row["selected"] = chart_metrics(exposures, outcomes, method != OPENING)
    if method in COMPARISONS and paired_status == "scored":
        row["control"] = chart_metrics(controls, outcomes, method != OPENING)
    return row


def summarize_methods(rows, method):
    scored = [r for r in rows if r["status"] == "scored"]
    counts = Counter(r["status"] for r in rows)
    by_day = defaultdict(list)
    for r in scored:
        by_day[r["as_of"][:10]].append(r["selected"])
    metrics = ["gross_pct", "favorable_pct"]
    if method != OPENING:
        metrics.append("revisit_pct")
    means = grouped_metrics(by_day, metrics, ())
    gross = means["gross_pct"]
    totals = {k: sum(r["selected"][k] for r in scored) for k in ("wins", "flats", "losses", "charts")}
    return {"scans": len(rows), "candidate_scans": sum(bool(r["picks"]) for r in rows),
            "candidate_charts": sum(len(r["picks"]) for r in rows),
            "abstentions": counts["abstention"], "unmatched": counts["unmatched"],
            "incomplete_outcomes": counts["incomplete_outcomes"], "scored_scans": len(scored),
            "distinct_stock_days": len({(r["as_of"][:10], s) for r in scored for s in r["picks"]}),
            "scored_charts": totals.pop("charts"), **totals, "revisit_pct": None, **means,
            "net_pct_by_cost_bps": {str(bps): gross - bps / 100 if gross is not None else None for bps in COSTS_BPS}}


def summarize_comparison(rows, method):
    paired = [r for r in rows if r["comparison_status"] == "scored"]
    by_day = defaultdict(list)
    fields = ["gross", "favorable"]
    if method != OPENING:
        fields.append("revisit")
    keys = [k for f in fields for k in (f"selected_{f}_pct", f"control_{f}_pct", f"{f}_difference_pp")]
    for r in paired:
        observation = {}
        for f in fields:
            selected, control = r["selected"][f + "_pct"], r["control"][f + "_pct"]
            observation.update({f"selected_{f}_pct": selected, f"control_{f}_pct": control,
                                f"{f}_difference_pp": selected - control})
        by_day[r["as_of"][:10]].append(observation)
    counts = Counter(r["comparison_status"] for r in rows)
    metrics = grouped_metrics(by_day, keys, [f + "_difference_pp" for f in fields])
    # Both sides are charged exactly the same assumed friction per unit of stock notional.
    metrics["net_difference_pp_by_cost_bps"] = {str(bps): metrics["gross_difference_pp"] for bps in COSTS_BPS}
    return {"paired_scans": len(paired), "paired_picks": sum(len(r["picks"]) for r in paired),
            "paired_controls": sum(r["control_count"] for r in paired),
            "shared_picks": sum(r["shared_count"] for r in paired),
            "no_controls": counts["no_controls"], "incomplete_outcomes": counts["incomplete_outcomes"],
            "abstentions": counts["abstention"], "unmatched": counts["unmatched"],
            "base_pick_opportunities": sum(r["base_pick_count"] for r in rows),
            "base_nonempty_skipped_scans": sum(r["base_pick_count"] > 0 and not r["picks"] for r in rows),
            **metrics}


def score_methods(frozen, index):
    """Only the scoring pass reads the delayed six-bar windows. The frozen ledger is never mutated."""
    scan_rows = []
    by_day = defaultdict(list)
    for scan in frozen:
        outcomes = stock_outcomes(scan, index)
        methods = {m: compare_scan(scan, m, outcomes) for m in METHODS}
        by_day[scan["as_of"][:10]].append(methods)
        scan_rows.append({"as_of": scan["as_of"], "underlyings": outcomes})
    def summary(scans):
        return {"methods": {m: summarize_methods([s[m] for s in scans], m) for m in METHODS},
                "comparisons": {m: summarize_comparison([s[m] for s in scans], m) for m in COMPARISONS}}
    return {"blind_sha256": blind_digest(frozen), "scans": len(frozen),
            **summary([scan for scans in by_day.values() for scan in scans]),
            "days": {day: summary(rows) for day, rows in by_day.items()}, "outcomes": scan_rows}
