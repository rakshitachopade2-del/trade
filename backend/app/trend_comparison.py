"""Synthetic-only comparison. Every case is an alternative version of one fictional morning."""

import argparse
from datetime import datetime, time, timedelta
from decimal import Decimal
import json
from math import isfinite
from statistics import fmean

from . import behaviour_examples as ex, combined_assessment, combined_demo, condition_examples, stock_behaviour
from .ideas.evidence import daily_features
from .loader import IST, parse_timestamp
from .models import Bar
from .relative_moves import close_return_pct
from .sector_pullback import STEP

RULE = "fictional-opening-trend-v1"
METHODS = ("opening_reversal", "opening_continuation", "prior_trend", "combined", "combined_with_trend")
BACKGROUNDS = {"rising": 1, "falling": -1, "flat": 0}
DAYS = ex.DAYS[-52:-1]  # Exactly 51 scheduled sessions before the fictional review.
COSTS = (5, 10)


def daily_bars(data, background):
    """Keep the existing first 15 minutes and prior level. Invent only daily context."""
    symbol = data["symbol"]
    slope = BACKGROUNDS[background]
    result = []
    for i, session in enumerate(data["history"][-51:]):
        stock = next(s for s in session.snapshot.stocks if s.instrument.symbol == symbol)
        if not stock.bars or symbol in session.snapshot.ex_dates:
            continue
        if i == 50:
            result.extend(data["prior"])
            continue
        opening = stock.bars[0].bar_start
        end = opening.replace(hour=15, minute=30)
        close = round(100 + slope * (i - 50) * 0.08, 2)
        high = max(close, *(b.high for b in stock.bars))
        low = min(close, *(b.low for b in stock.bars))
        result.append(Bar(symbol, opening, end, end + STEP, stock.bars[0].open, high, low,
                          close, 9000, ex.SOURCE))
    return tuple(result)


def trend(symbol, bars, as_of):
    """First observable version per scheduled day. Gaps stay missing, with no older substitutes."""
    if as_of.utcoffset() is None or as_of.astimezone(IST).date() != ex.DAYS[-1]:
        raise ValueError("The synthetic review requires the dated fixture clock.")
    bars = tuple(bars)
    rows = []
    for day in DAYS:
        start = datetime.combine(day, time(9, 15), IST)
        end = datetime.combine(day, time(15, 30), IST)
        known = [b for b in bars if b.symbol == symbol and b.bar_start == start and b.bar_end == end
                 and b.bar_end <= as_of and b.available_at <= as_of]
        if not known:
            continue
        b = min(known, key=lambda bar: bar.available_at)
        if (any(r != b and r.available_at == b.available_at for r in known)
                or b.source != ex.SOURCE or b.available_at < end or type(b.volume) is not int or b.volume <= 0
                or any(type(v) not in (float, int) or not isfinite(v) or v <= 0
                       for v in (b.open, b.high, b.low, b.close))
                or not b.low <= b.open <= b.high or not b.low <= b.close <= b.high):
            continue
        rows.append(dict(date=day, high=b.high, low=b.low, open=b.open, close=b.close,
                         volume=b.volume, available_at=b.available_at))
    result = dict(source=ex.SOURCE, planned=51, observed=len(rows), first=DAYS[0].isoformat(),
                  last=DAYS[-1].isoformat(), direction=None, ema20=None, ema50=None, available_at=None)
    if len(rows) == 51:
        features = daily_features(rows, ex.DAYS[-1], ex.SOURCE)
        result.update(direction=features["trend"]["value"], available_at=features["trend"]["as_of"],
                      ema20=features["ema20"]["value"], ema50=features["ema50"]["value"])
    return result


def _interpret(combined, direction, verdict):
    if combined is None or direction is None:
        return "Missing evidence"
    if combined == 0:
        return "Opening review abstained"
    if direction == 0:
        return "Mixed prior trend"
    if verdict == "reversal":
        return "Possible pullback ending" if combined == direction else "Turn against the prior trend"
    return "Continuation with the prior trend" if combined == direction else "Break against the prior trend"


def freeze(case, background):
    """Commit all five directions before constructing the artificial follow-through path."""
    data = combined_demo.inputs(case)
    row = combined_assessment.assess(**data)
    daily = trend(row["symbol"], daily_bars(data, background), parse_timestamp(row["as_of"]))
    move = row["stock"]["move_pct"]
    sign = (move > 0) - (move < 0)
    direction = {"up": 1, "down": -1, "mixed": 0, None: None}[daily["direction"]]
    # A measured decision to wait is zero. A missing prerequisite is unknown.
    combined = {"reversal": -sign, "continuation": sign, "wait": 0}[row["verdict"]]
    if (row["level"] is None or row["history"]["unusual"] is None or row["stock"]["gap_pp"] is None
            or row["market"]["direction"] == "unknown" or row["news"]["coverage"] != "complete"):
        combined = None
    aligned = None if combined is None or direction is None else combined if combined == direction else 0
    sides = dict(zip(METHODS, (-sign, sign, direction, combined, aligned), strict=True))
    return dict(mode="synthetic", rule=RULE, case=case, background=background, symbol=row["symbol"],
                as_of=row["as_of"], source=row["stock"]["price_source"], opening_pct=move, daily=daily,
                opening_rule=row["rule"], opening_inputs=row["rules"], verdict=row["verdict"],
                news=row["news"]["kind"], coverage=row["news"]["coverage"], sides=sides,
                interpretation=_interpret(combined, direction, row["verdict"]))


def score(frozen, bars, *, as_of):
    """Ignore the first five minutes after the 09:30 close. No backfill beyond 10:10."""
    review = parse_timestamp(frozen["as_of"])
    start = datetime.combine(review.date(), time(9, 35), IST)
    end = start + 6 * STEP
    deadline = end + STEP
    if (frozen["mode"] != "synthetic" or frozen["rule"] != RULE or frozen["source"] != condition_examples.SOURCE
            or set(frozen["sides"]) != set(METHODS) or frozen["case"] not in combined_demo.CASES
            or any(s is not None and (type(s) is not int or s not in (-1, 0, 1)) for s in frozen["sides"].values())
            or as_of.utcoffset() is None or as_of < review or review + timedelta(minutes=1) > start):
        raise ValueError("Invalid synthetic review or scoring clock.")
    rows = stock_behaviour._bars(tuple(bars), frozen["symbol"], start, 6, min(deadline, as_of), frozen["source"])
    move = close_return_pct(rows[0].open, rows[-1].close) if rows else None
    status = "measured" if rows else "pending" if as_of < deadline else "missing"
    net = {}
    for method, side in frozen["sides"].items():
        net[method] = None if side is None or move is None else {
            f"at_{bp}bp_pct": float(move * side - Decimal(bp) / 100 * abs(side)) for bp in COSTS}
    return dict(frozen=frozen, start=start.isoformat(), end=end.isoformat(), as_of=as_of.isoformat(),
                status=status, received_at=max(b.available_at for b in rows).isoformat() if rows else None,
                underlying_pct=float(move) if rows else None, net=net)


def comparison():
    plans = [freeze(case, background) for case in combined_demo.CASES for background in BACKGROUNDS]
    rows = []
    for plan in plans:
        case = plan["case"]
        data = combined_demo.inputs(case)
        # The same fictional stress paths as the walkthrough, fixed across all five methods and backgrounds.
        stress = {"extend": -1, "catchup": -1, "decline": 1}.get(case, 0)
        path = combined_demo.later_bars(plan["symbol"], data["decision"], stress=stress)
        rows.append(score(plan, path, as_of=datetime.combine(ex.DAYS[-1], time(10, 10), IST)))
    matched = [r for r in rows if all(r["net"][m] is not None for m in METHODS)]
    summary = {}
    for method in METHODS:
        active = [r for r in matched if r["frozen"]["sides"][method]]

        def means(group):
            return {str(bp): fmean(r["net"][method][f"at_{bp}bp_pct"] for r in group)
                    if group else None for bp in COSTS}

        summary[method] = dict(missing_inputs=sum(r["frozen"]["sides"][method] is None for r in rows),
                               active=len(active), abstained=len(matched) - len(active),
                               mean_net_pct=means(matched), active_mean_net_pct=means(active))
    return dict(mode="synthetic", rule=RULE, label="SYNTHETIC · Artificial prices and outcomes on one fictional date",
                cases=len(rows), matched=len(matched), unmeasured=sum(r["status"] != "measured" for r in rows),
                methods=summary, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    report = comparison()
    if parser.parse_args().json:
        print(json.dumps(report, ensure_ascii=False, allow_nan=False))
    else:
        print(report["label"], RULE)
        print(f'{report["cases"]} variants · {report["matched"]} matched · {report["unmeasured"]} unmeasured outcomes')
        print("09:35–10:05 IST · Signed underlying means over matched variants including waits · software checks only")
        for method, item in report["methods"].items():
            means = item["mean_net_pct"]
            active = item["active_mean_net_pct"]["10"]
            print(method, f'{item["missing_inputs"]} missing inputs · {item["active"]} active · {item["abstained"]} waits',
                  *(f'{bp}bp {means[str(bp)]:+.4f}%' if means[str(bp)] is not None else "unknown" for bp in COSTS),
                  f'· active only at 10bp {active:+.4f}%' if active is not None else "· active only unknown")
        print("The three backgrounds reuse each artificial outcome. They provide no independent market evidence.")
