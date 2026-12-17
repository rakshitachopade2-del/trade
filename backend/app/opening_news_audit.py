"""Offline timing audit of matched RSS records at two fixed opening checkpoints."""

import argparse
from contextlib import closing
from datetime import date, datetime, time, timedelta
import json
import sqlite3

from . import catalyst_sources as feeds, opening_news
from .exchange_brief import BRIEF_DB
from .loader import IST, parse_timestamp

RULE = "opening-news-timing-v1"


def _roster(db, cutoff):
    day = cutoff.date()
    row = db.execute("SELECT observed_at,data FROM catalyst_rosters WHERE day=? AND observed_at<=?",
                     (day.isoformat(), feeds.stamp(cutoff))).fetchone()
    if not row:
        return None
    data = json.loads(row[1])
    observed = parse_timestamp(row[0])
    previous = day - timedelta(days=1)
    while previous.weekday() >= 5:
        previous -= timedelta(days=1)
    if (observed.date() != day or observed > cutoff or parse_timestamp(data["observed_at"]) != observed
            or not previous <= date.fromisoformat(data["contract_date"]) <= day or not data["eligible"]):
        return None
    return data


def _snapshot(db, path, start, end, cutoff):
    roster = _roster(db, cutoff)
    result = dict(as_of=cutoff.isoformat(), status="missing_roster", matched_items=None)
    if not roster:
        return result, None

    # Only the half-open publication interval is counted. Feed coverage has its own 72h test.
    groups, checks = feeds.read_evidence(roster["eligible"], path=path, since=start, as_of=cutoff,
                                         published_through=end - timedelta(microseconds=1))
    coverage, sources, current = opening_news.source_coverage(checks, start, end, cutoff)
    searched = coverage != "unavailable"
    result.update(roster_at=roster["observed_at"], contract_date=roster["contract_date"],
                  status=coverage if searched else "missing_checks", both_kinds_checked_through_close=current,
                  checked_at={r["source"]: r["checked_at"] for r in sources})
    if not searched:
        return result, None
    matched = {}
    for symbol, items in groups.items():
        for item in items:
            published, seen = parse_timestamp(item["published_at"]), parse_timestamp(item["first_seen_at"])
            if (not start <= published < end or not published <= seen <= cutoff
                    or item["symbol"] != symbol or item["scope"] != "company"):
                raise ValueError("Inconsistent saved opening evidence.")
            matched[item["id"]] = item["content_hash"]
    result["matched_items"] = len(matched)
    return result, matched


def _day(db, path, day, as_of):
    start = datetime.combine(day, time(9, 15), IST)
    end = start + timedelta(minutes=15)
    early, late = end + timedelta(minutes=1), end + timedelta(minutes=20)
    initial, before = _snapshot(db, path, start, end, early)
    row = dict(day=day.isoformat(), initial=initial, review=None, changes=None)
    if late > as_of:
        return row
    row["review"], after = _snapshot(db, path, start, end, late)
    if before is not None and after is not None:
        # A corrected timestamp or issuer may bring an existing ID into this window.
        added = after.keys() - before.keys()
        prior = sum(1 for key in added if db.execute(
            "SELECT 1 FROM catalyst_items WHERE id=? AND seen_at<=? LIMIT 1", (key, feeds.stamp(early))).fetchone())
        row["changes"] = dict(late_first_seen=len(added) - prior, revised_into_window=prior,
                              changed_in_place=sum(before[k] != after[k] for k in before.keys() & after.keys()),
                              no_longer_matched=len(before.keys() - after.keys()))
    return row


def audit(as_of, *, path=BRIEF_DB):
    """Select dates with saved roster or check records by as-of. No reads from broker storage."""
    cutoff = parse_timestamp(as_of)
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        days = db.execute("""SELECT day FROM catalyst_rosters WHERE observed_at<=?
                             UNION SELECT substr(checked_at,1,10) FROM catalyst_checks WHERE checked_at<=?
                             ORDER BY 1""", (feeds.stamp(cutoff), feeds.stamp(cutoff)))
        dates = (date.fromisoformat(raw) for raw, in days)
        rows = [_day(db, path, day, cutoff) for day in dates
                if datetime.combine(day, time(9, 31), IST) <= cutoff]
    paired = [row for row in rows if row["changes"] is not None]
    totals = dict(saved_dates=len(rows), paired_dates=len(paired),
                  unavailable_initial=sum(r["initial"]["matched_items"] is None for r in rows),
                  complete_initial=sum(r["initial"]["status"] == "complete" for r in rows),
                  pending_review=sum(r["review"] is None for r in rows))
    if paired:
        totals.update(initial_items=sum(r["initial"]["matched_items"] for r in paired),
                      review_items=sum(r["review"]["matched_items"] for r in paired),
                      **{key: sum(r["changes"][key] for r in paired) for key in paired[0]["changes"]})
    return dict(rule=RULE, as_of=cutoff.isoformat(), coverage_rule=opening_news.RULE,
                sources=[f.key for f in feeds.FEEDS], window="[09:15,09:30) IST",
                limits="Saved roster or feed-check dates only. Item totals use paired dates and distinct feed IDs. "
                       "Complete requires explicit continuous 72-hour history on all configured feeds. "
                       "Partial coverage cannot establish absence of news. No price or causality test.",
                days=rows, totals=totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, help="ISO timestamp with UTC offset")
    args = parser.parse_args()
    try:
        report = audit(args.as_of)
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Opening news audit unavailable ({type(error).__name__}).\n")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
