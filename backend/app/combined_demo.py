"""Offline, fictional opening scenarios. Each row is a separate possible morning."""

import argparse
from dataclasses import replace
from datetime import datetime, time, timedelta
from functools import cache
import json

from . import behaviour_examples as ex, condition_examples as paths, opening_news_demo as headlines
from .combined_assessment import assess, technical_check
from .loader import IST
from .market_conditions import References
from .models import Bar, Instrument
from .sector_pullback import STEP, freeze, review
from .stock_behaviour import Session

CASES = {
    "reject": "Back below resistance",
    "filing": "Same chart, quarterly results",
    "partial": "Same chart, incomplete news",
    "choppy": "Same chart, choppy market",
    "typical": "Same move, different history",
    "bounce": "Back above support",
    "extend": "Break higher with the sector",
    "catchup": "Peers catch up to the stock",
    "decline": "Break lower with the sector",
    "new": "Only eight earlier openings",
    "missing": "Previous range arrived late",
}


@cache
def _history():
    return tuple(Session(ex.opening(day)) for day in ex.DAYS[:-1])


def inputs(case):
    if case not in CASES:
        raise ValueError("Unknown synthetic opening.")
    symbol = {"bounce": "DEMO_FALL", "decline": "DEMO_FALL", "typical": "DEMO_SWIFT",
              "new": "DEMO_NEW"}.get(case, "DEMO_STEADY")
    today = ex.opening(ex.DAYS[-1])
    opening = today.actions_at
    stock, peers, market = (101, 103, 102), (100, 100.1, 100.2), (100.1, 99.95, 100)
    if case in ("extend", "decline", "catchup"):
        stock, peers, market = (101, 103, 104), (100.2, 100.5, 100.8), (100.2, 100.4, 100.6)
    if case == "catchup":
        peers = (100.2, 100.5, 101.7)
    if case == "choppy":
        market = (101, 99, 100)
    if case in ("bounce", "decline"):
        stock, peers, market = (tuple(round(200 - p, 2) for p in path) for path in (stock, peers, market))

    # Only the focal company's sector changes. Freeze the same universe at both stops.
    def snapshot(count):
        members = []
        for member in today.stocks:
            name = member.instrument.symbol
            prices = stock if name == symbol else peers if name.startswith(symbol + "_") else None
            bars = paths._bars(name, opening, prices) if prices else member.bars
            members.append(replace(member, bars=bars[:count]))
        return replace(today, stocks=tuple(members), as_of=opening + count * STEP + timedelta(minutes=1))

    decision = review(freeze(snapshot(2)), snapshot(3))
    index = Instrument("DEMO_INDEX", "Fictional index", "", "benchmark", opening, paths.SOURCE)
    refs = References(index, paths._bars(index.symbol, opening, market), None, ())
    previous = datetime.combine(ex.DAYS[-2], time(9, 15), IST)
    end = previous.replace(hour=15, minute=30)
    received = today.as_of + STEP if case == "missing" else end + STEP
    prior = Bar(symbol, previous, end, received, 100, 102.5, 97.5, 100, 9000, ex.SOURCE)
    checks = headlines._checks(today.as_of)
    if case != "partial":
        for check in checks:
            check["covered_from"] = (opening - timedelta(days=4)).isoformat()
    filings, results, news = headlines.feeds.FEEDS[:3]
    items = [headlines._item(symbol, filings, "Board meeting to consider quarterly results", end, end + STEP)]
    if case == "filing":
        seen = opening + 2 * STEP
        items.append(headlines._item(
            symbol, results, "Steady Works · quarterly financial results", opening + STEP, seen,
            attachment=dict(quarterly_verified=True, symbol=symbol, reporting_period="Quarterly",
                            period_end="2026-09-30", observed_at=seen.isoformat())))
    if case == "bounce":
        items = [headlines._item(symbol, news, "Falling Star shares slide in early trading",
                                 opening + STEP, opening + 2 * STEP)]
    return dict(symbol=symbol, decision=decision, refs=refs, calendar=ex.DAYS, calendar_source=ex.SOURCE,
                history=_history(), prior=(prior,), items=items, checks=checks)


def later_bars(symbol, decision, *, stress=0):
    """A separate fictional path for reading the indicators, never used by the assessment."""
    member = next(s for s in decision.snapshot.stocks if s.instrument.symbol == symbol)
    closes = [b.close for b in member.bars]
    # Two stress paths run against the opening trend. Neither is a measured outcome.
    for i in range(17):
        change = (i % 5 - 2) * 0.12 + i * 0.02
        if stress:
            change = stress * (0.13 * (i + 1) + (i % 3 - 1) * 0.09 + (1.5 if i == 16 else 0))
        closes.append(round(closes[2] + change, 2))
    return paths._bars(symbol, member.bars[0].bar_start, closes)[3:]


def examples():
    result = []
    for case, title in CASES.items():
        data = inputs(case)
        row = assess(**data)
        note = row["news"]
        if note["lead"]:
            note["lead"]["url"] = None
        for i, check in enumerate(note["checks"], 1):
            check.update(source=f"demo_{i}", source_label=f"Synthetic feed {i}")
        stress = {"extend": -1, "catchup": -1, "decline": 1}.get(case, 0)
        extra = later_bars(row["symbol"], data["decision"], stress=stress)
        later = technical_check(row["symbol"], data["decision"], extra[:-1] if case == "missing" else extra)
        result.append(dict(id=case, title=title, mode="synthetic", later=later, **row))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    rows = examples()
    if args.json:
        print(json.dumps(rows, allow_nan=False, ensure_ascii=False))
    else:
        print("SYNTHETIC · Independent scenarios only ·", rows[0]["rule"], rows[0]["as_of"])
        for row in rows:
            print(f'{row["title"]} · {row["verdict"]} · {row["reasons"][0]}')
