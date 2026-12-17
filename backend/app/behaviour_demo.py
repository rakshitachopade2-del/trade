"""Build the offline stock behaviour exercise using fictional data only."""

import argparse
from datetime import datetime, time, timedelta
import json

from . import behaviour_examples as ex
from .loader import IST
from .stock_behaviour import FilingCheck, Release, Session, profiles


def example_sessions():
    result = []
    for i, day in enumerate(ex.DAYS):
        snapshot = ex.opening(day)
        previous = ex.DAYS[i - 1] if i else day - timedelta(days=1)
        close = datetime.combine(previous, time(15, 30), IST)
        covered = frozenset(s for j, s in enumerate(ex.NAMES) if (i + j) % 13 and s != "DEMO_NEW")
        # Fictional results and a board notice that never counts as a release.
        events = tuple(
            Release(symbol, close + timedelta(hours=1), close + timedelta(hours=1, minutes=1), ex.SOURCE)
            for symbol, index in (("DEMO_STEADY", 21), ("DEMO_SWIFT", 2), ("DEMO_FALL", 39),
                                  ("DEMO_SWIFT", 60)) if i == index
        )
        if i == 60:
            events += (Release("DEMO_STEADY", close, close, ex.SOURCE, "board_meeting"),)
        filings = FilingCheck(close, datetime.combine(day, time(9, 30), IST), snapshot.as_of,
                              covered, ex.SOURCE, events)
        result.append(Session(snapshot, filings, ex.later(day)))
    return tuple(result)


def examples():
    sessions = example_sessions()
    rows = profiles(ex.NAMES, ex.DAYS, sessions, as_of=sessions[-1].snapshot.as_of, calendar_source=ex.SOURCE)
    return [dict(mode="synthetic", **row) for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Include individual observations and sources.")
    args = parser.parse_args()
    rows = examples()
    if args.json:
        print(json.dumps(rows, allow_nan=False, ensure_ascii=False))
        return
    print(ex.SOURCE)
    print(rows[0]["as_of"], rows[0]["rule"])
    for row in rows:
        current, h, s = row["current"], row["history"], row["similar"]
        size = ("insufficient history" if h["unusual"] is None
                else "above P90" if h["unusual"] else "at or below P90")
        follow = f'{s["reversed"]}/{s["measured"]} turned' if s["measured"] else "no measured matches"
        print(row["symbol"], f'{current["move_pct"]:+.2f}%', f'{current["gap_pp"]:+.2f} pp vs peers',
              f'{h["observed"]}/{h["planned"]} openings', size, follow)


if __name__ == "__main__":
    main()
