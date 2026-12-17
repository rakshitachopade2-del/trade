"""Offline synthetic checks for the opening pullback evaluator. No market evidence."""

from datetime import date, datetime, time, timedelta

from . import sector_pullback as rule
from .loader import IST
from .models import Bar, Eligibility, Instrument
from .pullback_evaluation import VERSION as STUDY, assess, score_day

SOURCE = "SYNTHETIC · fictional prices, listings and weekdays"
FIRST = date(2026, 1, 5)  # Monday. No exchange calendar is used.
SESSIONS = tuple(FIRST + timedelta(weeks=w, days=d) for w in range(12) for d in range(5))
ONE_EXCEPTION = (0,) * 10 + (-12,) + (0,) * 49
SCENARIOS = (
    ("Ten favorable days", (-1,) * 10, "in_progress"),
    ("One exceptional day", ONE_EXCEPTION, "failed"),
    ("Adverse control", (1,) * 60, "failed"),
    ("Positive average with uneven weeks", (-1,) * 35 + (1,) * 25, "inconclusive"),
    ("Favorable control", (-1,) * 60, "replication_required"),
)


def _bar(symbol, start, opening, close):
    end = start + rule.STEP
    return Bar(symbol, start, end, end + timedelta(seconds=2), opening, max(opening, close),
               min(opening, close), close, 100, SOURCE)


def _snapshot(day, count):
    opening = datetime.combine(day, time(9, 15), IST)
    stocks = []
    for sector, leader in (("A", (100, 103, 102)), ("B", (100, 102, 103))):
        for i in range(4):
            name = f"DEMO_{sector}{i}"
            closes = leader if i == 0 else (100, 100, 100)
            previous = (100, *closes)
            bars = tuple(_bar(name, opening + j * rule.STEP, previous[j], closes[j]) for j in range(count))
            stocks.append(rule.Stock(Instrument(name, name, sector, "underlying", opening, SOURCE),
                                     Eligibility(name, "eligible", opening, None, opening, SOURCE), bars))
    stamp = opening + count * rule.STEP + timedelta(minutes=1)
    return rule.Snapshot(stamp, tuple(stocks), opening, SOURCE, frozenset())


def _decision(day):
    frozen = rule.freeze(_snapshot(day, 2))
    return rule.review(frozen, _snapshot(day, 3))


def _outcomes(day, move_pct):
    # Both leaders rose. Only A turned by 09:30. Keep B flat for the control.
    entry = datetime.combine(day, time(9, 35), IST)
    for name, price, change in (("DEMO_A0", 102, move_pct), ("DEMO_B0", 103, 0)):
        for i in range(6):
            close = price * (100 + change) / 100 if i == 5 else price
            yield _bar(name, entry + i * rule.STEP, price, close)


def run(moves):
    """Apply fictional price paths to identical pre-outcome decisions."""
    if not 1 <= len(moves) <= len(SESSIONS):
        raise ValueError("Expected 1 to 60 synthetic daily moves.")
    scores = []
    for day, change in zip(SESSIONS, moves):
        as_of = datetime.combine(day, time(10, 6), IST)
        scores.append(score_day(_decision(day), _outcomes(day, change), as_of=as_of))
    report = assess(SESSIONS, scores, registered_at=datetime.combine(FIRST - timedelta(days=1), time(8), IST),
                    as_of=as_of, calendar_source=SOURCE)
    return {"mode": "synthetic", **report}


def main():
    print(f"{SOURCE} · {rule.VERSION} · {STUDY}")
    print("Software checks only. These cases provide no evidence about market returns.")
    for label, moves, expected in SCENARIOS:
        result = run(moves)
        print(f"SYNTHETIC · {label} · {result['complete']} complete · {result['selective']} selective"
              f" · expected {expected} · actual {result['status']}")
        if result["status"] != expected:
            raise SystemExit("Unexpected synthetic result.")


if __name__ == "__main__":
    main()
