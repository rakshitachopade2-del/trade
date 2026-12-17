"""Separate synthetic walkthrough and descriptive splits of the fixed pullback study."""

import argparse
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import hashlib
import json
from statistics import fmean

from . import condition_examples as examples, market_conditions as conditions
from . import pullback_demo as demo, pullback_evaluation as study
from .loader import IST
from .sector_pullback import Review, STEP

VERSION = "opening-condition-breakdown-v1"
DESCRIPTIONS = {
    "reversal": ("Stock pulls back", "DEMO_A0 jumps while its peers stay flat. By 09:30 it has given back part of the move. That meets the reversal test, but the cause is unknown."),
    "continuation": ("Stock keeps climbing", "DEMO_A0 keeps pulling away from its peers. A large difference alone does not qualify as a reversal. Compare the other stock below."),
    "sector": ("Sector moves together", "The market is flat while all three sector peers rise together. DEMO_A0 ends close to its peers despite its earlier jump."),
    "uptrend": ("Rising market", "The market and the sector both climb. DEMO_A0 turns back toward them after a larger early move. Two different patterns can coexist."),
    "downtrend": ("Falling market", "The market and the sector both decline. DEMO_A0 initially falls further, then recovers toward the sector average."),
    "sideways": ("Quiet market", "The market stays in a narrow range. Both stocks follow their peers and neither makes the shortlist."),
    "volatile": ("Wide swings", "The market ends where it started after swinging in both directions. Compare the range with the quiet market example."),
    "gap_fade": ("Opening gap narrows", "DEMO_A0 opens above its previous close. It gives back part of that gap and then turns higher. The chart starts at the open."),
    "gap_fill": ("Opening gap closes", "DEMO_A0 opens higher but closes the first 15 minutes at the previous close. The opening gap closes even though the stock is below its peers."),
    "missing": ("Missing references", "Peer prices still allow a comparison. The market direction and opening gaps stay unavailable because the benchmark and prior closes are missing."),
}


def inputs(case, day):
    decision, index, bars, prices = examples.example(case, day)
    # A made-up weekday calendar. Never infer exchange hours from these dates.
    prior = day - timedelta(days=3 if day.weekday() == 0 else 1)
    end = datetime.combine(prior, time(15, 30), IST)
    closes = tuple(conditions.PriorClose(symbol, end, end + STEP, price, examples.SOURCE)
                   for symbol, price in prices.items())
    return decision, conditions.References(index, bars, end, closes)


def walkthrough():
    cases = []
    for case, (title, explanation) in DESCRIPTIONS.items():
        data = conditions.classify(*inputs(case, date(2026, 1, 6)))
        focus = [r for r in data["stocks"] if r["symbol"] in ("DEMO_A0", "DEMO_B0")]
        cases.append({**data, "mode": "synthetic", "id": case, "title": title,
                      "explanation": explanation, "stocks": focus})
    return cases


@dataclass(frozen=True, slots=True)
class Label:
    decision: Review
    references: conditions.References
    digest: str


def _digest(data):
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def label(decision, references):
    return Label(decision, references, _digest(conditions.classify(decision, references)))


def _contribution(score, indices, bp):
    # Only the original slots belonging to this category contribute. Match the
    # confirmed count within the category and day, never refill a skipped slot.
    picks = score.decision.shortlist.picks
    kept = [i for i in indices if picks[i].symbol in score.decision.confirmed]
    n, k = len(indices), len(kept)
    cost = Decimal(bp) / 100
    all_net = sum(score.reversals[i] - cost for i in indices)
    totals = dict(confirmed=sum(score.reversals[i] - cost for i in kept), unfiltered=all_net,
                  continuation=sum(-score.reversals[i] - cost for i in kept),
                  random=all_net * k / n if n else 0)
    return {name: float(net / study.SLOTS) for name, net in totals.items()}


def _group(days):
    counts = [(len(ix), sum(d.decision.shortlist.picks[i].symbol in d.decision.confirmed
                            for i in ix)) for d, ix in days]
    result = dict(sessions=len(days), candidates=sum(n for n, _ in counts),
                  kept=sum(k for _, k in counts), selective=sum(0 < k < n for n, k in counts))
    for bp in (10, 5):
        rows = [_contribution(day, ix, bp) for day, ix in days]
        result[f"mean_{bp}bp_pct"] = {key: fmean(r[key] for r in rows) for key in rows[0]}
    return result


def breakdown(sessions, pairs, *, registered_at, as_of, calendar_source):
    """Score descriptive subgroups only after the independent parent evaluation has closed."""
    if as_of.utcoffset() is None:
        raise ValueError("An aware evaluation timestamp is required.")
    visible = [(tag, score) for tag, score in pairs if score.as_of <= as_of]
    parent = study.assess(sessions, [d for _, d in visible], registered_at=registered_at,
                          as_of=as_of, calendar_source=calendar_source)
    result = {key: parent[key] for key in ("calendar_source", "registered_at", "as_of", "sources",
                                          "complete", "selective", "pending", "unavailable")}
    result.update(version=VERSION, label_rule=conditions.RULE, parent_version=study.VERSION,
                  parent_status=parent["status"], scope="Exploratory underlying-stock comparison only")
    groups = defaultdict(lambda: defaultdict(list))
    tags, sources = [], set(parent["sources"])
    for tag, score in sorted(visible, key=lambda pair: pair[1].session):
        data = conditions.classify(tag.decision, tag.references)
        if tag.decision != score.decision or tag.digest != _digest(data):
            raise ValueError("The opening labels do not match the original review.")
        if score.status != "complete" or "primary_10bp" not in parent:
            continue
        sources.update(data["sources"])
        tags.append(dict(session=score.session.isoformat(), as_of=data["as_of"], sha256=tag.digest))
        market = data["market"]
        width = {None: "unknown", True: "wide", False: "below_threshold"}[market["high_range"]]
        picks = score.decision.shortlist.picks
        for axis, value in (("direction", market["direction"]), ("range", width),
                            ("market_gap", market["gap_state"])):
            groups[axis][value].append((score, range(len(picks))))
        by_symbol = {r["symbol"]: r for r in data["stocks"]}
        for axis, field in (("stock_pattern", "driver"), ("stock_gap", "gap_state")):
            subsets = defaultdict(list)
            for i, pick in enumerate(picks):
                subsets[by_symbol[pick.symbol][field]].append(i)
            for value, indices in subsets.items():
                groups[axis][value].append((score, indices))
    if groups:
        result["sources"] = sorted(sources)
        result["labels"] = tags
        result["groups"] = {axis: {key: _group(days) for key, days in values.items()}
                            for axis, values in groups.items()}
    return result


def _outcomes(decision, cycle):
    # Vary the fictional later prices independently of which case was recognized.
    day = decision.snapshot.as_of.date()
    entry = datetime.combine(day, time(9, 35), IST)
    for i, pick in enumerate(decision.shortlist.picks):
        move = (-0.8, 0.5, 0.0, 0.8, -0.5, 0.0)[(cycle + i) % 6]
        for j in range(6):
            bar = demo._bar(pick.symbol, entry + j * STEP, 100, 100 + (move if j == 5 else 0))
            yield replace(bar, source=examples.SOURCE)


def synthetic_study():
    sessions = demo.SESSIONS
    # Freeze all labels before constructing any later candles.
    frozen = [label(*inputs(examples.CASES[i % len(examples.CASES)], day)) for i, day in enumerate(sessions)]
    pairs = []
    for i, tag in enumerate(frozen):
        bars = _outcomes(tag.decision, i // len(examples.CASES))
        score = study.score_day(tag.decision, bars, as_of=datetime.combine(sessions[i], time(10, 6), IST))
        pairs.append((tag, score))
    report = breakdown(sessions, pairs, registered_at=datetime.combine(sessions[0], time(8), IST),
                       as_of=pairs[-1][1].as_of, calendar_source=examples.SOURCE)
    return {"mode": "synthetic", **report}


def main():
    parser = argparse.ArgumentParser(description="Synthetic software checks for opening conditions.")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--examples", action="store_true")
    options.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.examples or args.json:
        print(json.dumps(walkthrough() if args.examples else synthetic_study(), allow_nan=False))
        return
    print("SYNTHETIC software checks only · Fictional prices and sessions · No market evidence")
    report = synthetic_study()
    print(f"{report['complete']} sessions · {report['selective']} with a choice · {report['label_rule']}")
    for axis, groups in report["groups"].items():
        print(axis, "·", " · ".join(f"{key} {r['sessions']} days" for key, r in groups.items()))


if __name__ == "__main__":
    main()
