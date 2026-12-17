"""Read-only retrospective of first-session closes after verified quarterly filings."""

import argparse
from collections import Counter
from datetime import datetime
import json
from math import isfinite
import sqlite3

from . import earnings_reaction_store as store
from .loader import IST, parse_timestamp

RULE = "earnings-gap-at-first-close-v1"
MIN_PCT = 0.25
LABELS = ("small_gap", "extended", "little_change", "partial_retracement", "fully_retraced", "unmeasured")


def _day_one(event):
    return next((d for d in event["days"] if d["day"] == 1), None)


def classify(event):
    """Use the first eligible opening and close only. A later day cannot replace day one."""
    first = _day_one(event)
    if not first or first["status"] != "scored" or not event["opening_gap"]:
        return "unmeasured"
    gap = event["opening_gap"]["stock_pct"]
    change, end = first["from_open_pct"], first["stock_pct"]
    if any(type(x) not in (float, int) or not isfinite(x) for x in (gap, change, end)):
        return "unmeasured"
    if abs(gap) < MIN_PCT:
        return "small_gap"
    if gap * end <= 0:
        return "fully_retraced"
    if abs(change) < MIN_PCT:
        return "little_change"
    return "extended" if gap * change > 0 else "partial_retracement"


def summarize(events):
    counts = {}
    for event in events:
        counts.setdefault(event["symbol"], Counter())[classify(event)] += 1
    return {symbol: dict(releases=sum(group.values()), measured=sum(group.values()) - group["unmeasured"],
                         **{key: group[key] for key in LABELS}) for symbol, group in sorted(counts.items())}


def _detail(event):
    first = _day_one(event) or {}
    label = classify(event)
    return dict(symbol=event["symbol"], period_end=event["period_end"], released_at=event["released_at"],
                session_one=event["session_one"], gap_pct=(event["opening_gap"] or {}).get("stock_pct"),
                from_open_pct=first.get("from_open_pct"), close_pct=first.get("stock_pct"), label=label,
                reason=(first.get("reason") or event.get("reason")) if label == "unmeasured" else None)


def load_saved(cutoff, *, directory=store.INPUT_DIR, database=store.INPUT_DIR.parent / "earnings" / "brief.sqlite3",
               include_events=False):
    """Rebuild from local inputs and verify the previously saved study before describing it."""
    saved = store.load_study(database)
    if (not saved or cutoff.utcoffset() is None or parse_timestamp(saved["saved_at"]) > cutoff
            or parse_timestamp(store.AS_OF) > cutoff):
        raise ValueError("No completed earnings study available at that time.")
    filings = json.loads((directory / "releases.json").read_bytes())
    market = json.loads((directory / "prices.json").read_bytes())
    release_id, market_id = store.digest(filings), store.digest(market)
    run_id = store.digest([store.STUDY, store.reaction.RULE_VERSION, store.AS_OF, release_id, market_id])
    if (release_id, market_id, run_id) != (saved["release_input"], saved["market_input"], saved["id"]):
        raise ValueError("Study inputs differ from the saved run.")
    expected = store.score(filings, market, store.AS_OF)
    def key(event):
        return event["symbol"], event["period_end"]

    if (sorted(saved["events"], key=key) != sorted(expected["events"], key=key)
            or any(saved.get(k) != v for k, v in expected.items() if k != "events")):
        raise ValueError("The saved study could not be reproduced.")
    report = dict(rule=RULE, cutoff=cutoff.astimezone(IST).isoformat(), threshold_pct=MIN_PCT,
                  study=saved["study"], study_id=run_id, study_rule=saved["rule_version"],
                  study_as_of=saved["as_of"], saved_at=saved["saved_at"], by_symbol=summarize(saved["events"]))
    if include_events:
        report["events"] = [_detail(e) for e in saved["events"]]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", help="Study availability cutoff, including timezone offset.")
    parser.add_argument("--events", action="store_true", help="Include private per-quarter observations.")
    args = parser.parse_args()
    try:
        report = load_saved(parse_timestamp(args.as_of) if args.as_of else datetime.now(IST),
                            include_events=args.events)
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError) as exc:
        parser.exit(1, f"Cannot verify the local earnings study. {exc}\n")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
