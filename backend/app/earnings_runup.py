"""Offline, descriptive counts of first-session earnings gaps by prior price direction."""

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
import json
from math import isfinite
import sqlite3

from . import earnings_behaviour as gaps
from . import earnings_price_sources as calendar
from . import earnings_reaction_store as store
from .loader import IST, parse_timestamp

RULE = "earnings-prior-20-sessions-v1"
INTERVALS = 20


def scheduled_days():
    """Use the pilot's circulars independently of the observed price dates."""
    holidays = {day for block in calendar.HOLIDAYS.values() for day in block.split()}
    day = calendar.START
    while day <= calendar.END:
        if str(day) in calendar.SPECIAL or (day.weekday() < 5 and str(day) not in holidays):
            yield str(day)
        day += timedelta(days=1)


def _index(rows, key):
    result = {}
    for row in rows:
        identity = key(row)
        if identity in result:
            raise ValueError("Duplicate daily evidence.")
        result[identity] = row
    return result


def _time(value):
    try:
        return parse_timestamp(value)
    except ValueError:
        return None


def prior_direction(symbol, first, *, sessions, prices, actions, coverage, schedule, sources):
    """Freeze before the eligible open. No filing content or reaction price enters this function."""
    if first not in schedule or schedule.index(first) < INTERVALS + 1:
        return None, "short_calendar"
    end = schedule.index(first)
    window = schedule[end - INTERVALS - 1:end]
    opening = datetime.combine(date.fromisoformat(first), store.reaction.OPEN, IST)
    if sorted(day for day in sessions if window[0] <= day < first) != window:
        return None, "irregular_or_missing_session"
    if not any(r["symbol"] == symbol and r["from"] <= window[0] and r["to"] >= first
               and r["source_id"] in sources for r in coverage):
        return None, "action_coverage_unknown"
    if any(r["symbol"] == symbol and window[0] <= r["ex_date"] <= first for r in actions):
        return None, "corporate_action"
    closes = []
    for day in window:
        session = sessions.get(day)
        close_time = datetime.combine(date.fromisoformat(day), store.reaction.CLOSE, IST)
        if (day in calendar.SPECIAL or not session or session.get("kind") != "regular"
                or session.get("source_id") not in sources
                or _time(session.get("close_at")) != close_time
                or _time(session.get("open_at")) != datetime.combine(
                    close_time.date(), store.reaction.OPEN, IST)):
            return None, "irregular_or_missing_session"
        row = prices.get((symbol, day), {})
        value = row.get("close")
        seen = _time(row.get("close_available_at"))
        if (row.get("source_id") not in sources or type(value) not in (float, int)
                or not isfinite(value) or value <= 0 or not seen or not close_time <= seen < opening):
            return None, "missing_or_unavailable_close"
        closes.append(value)
    if closes[-1] == closes[0]:
        return "flat", None
    return ("up" if closes[-1] > closes[0] else "down"), None


def summarize(events, market):
    """Cross-tabulate the verified pilot's first-close labels, retaining every cohort slot."""
    history = dict(sessions=_index(market["sessions"], lambda r: r["date"]),
                   prices=_index(market["prices"], lambda r: (r["symbol"], r["session"])),
                   actions=market["actions"], coverage=market["action_coverage"],
                   sources={r["source_id"] for r in market["sources"]}, schedule=list(scheduled_days()))
    groups = defaultdict(Counter)
    unknown = Counter()
    for event in events:
        if event["label"] == "unmeasured":
            unknown["unmeasured_first_session"] += 1
            continue
        direction, reason = prior_direction(event["symbol"], event["session_one"], **history)
        if reason:
            unknown[reason] += 1
            continue
        gap = "small" if event["label"] == "small_gap" else ("up" if event["gap_pct"] > 0 else "down")
        groups[direction, gap][event["label"]] += 1
    counts = [dict(prior=prior, gap=gap, total=sum(group.values()),
                   **{key: group[key] for key in gaps.LABELS if key != "unmeasured"})
              for (prior, gap), group in sorted(groups.items())]
    return dict(filings=len(events), paired=len(events) - sum(unknown.values()),
                unknown=dict(unknown), groups=counts)


def report(cutoff, *, directory=store.INPUT_DIR, database=store.INPUT_DIR.parent / "earnings" / "brief.sqlite3"):
    verified = gaps.load_saved(cutoff, directory=directory, database=database, include_events=True)
    market = json.loads((directory / "prices.json").read_bytes())
    filings = json.loads((directory / "releases.json").read_bytes())
    # Bind the prices read here to the exact run already reproduced by load_saved.
    run = store.digest([store.STUDY, store.reaction.RULE_VERSION, store.AS_OF,
                        store.digest(filings), store.digest(market)])
    if run != verified["study_id"] or market["version"] != "nse-earnings-pilot-prices-1":
        raise ValueError("Unexpected source bundle.")
    return dict(rule=RULE, study=verified["study"], study_id=run, study_as_of=verified["study_as_of"],
                source="NSE quarterly filings, daily cash prices, trading calendar and corporate actions",
                saved_at=verified["saved_at"], cutoff=verified["cutoff"], gap_rule=verified["rule"],
                prior_close_intervals=INTERVALS, threshold_pct=gaps.MIN_PCT,
                timing="Prior closes modeled available at 23:59:59 IST, frozen before the first eligible open.",
                scope="Retrospective cash-equity counts only. No causal or trading inference.",
                **summarize(verified["events"], market))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", help="Archive availability cutoff with timezone offset")
    args = parser.parse_args()
    try:
        result = report(parse_timestamp(args.as_of) if args.as_of else datetime.now(IST))
    except (KeyError, TypeError, OSError, ValueError, sqlite3.Error):
        parser.exit(1, "The local pilot or its evidence could not be verified for that cutoff.\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
