"""Synthetic stock histories for software checks. No market data or exchange calendar."""

from datetime import date, datetime, time, timedelta

from .loader import IST
from .models import Bar, Eligibility, Instrument
from .sector_pullback import STEP, Snapshot, Stock

SOURCE = "SYNTHETIC · fictional stocks, earnings context, listings and prices"
NAMES = {
    "DEMO_STEADY": "Steady Works",
    "DEMO_SWIFT": "Swift Circuits",
    "DEMO_FALL": "Falling Star",
    "DEMO_NEW": "New Leaf",
}
_SECTORS = ("Utilities", "Technology", "Metals", "Healthcare")
_TODAY = date(2026, 12, 16)
# Twelve fictional five-day weeks plus the review date. No exchange holidays inferred.
DAYS = tuple(d for d in (_TODAY - timedelta(days=i) for i in range(84, -1, -1)) if d.weekday() < 5)


def _eligible(symbol, day):
    return symbol != "DEMO_NEW" or day >= DAYS[-9]


def _moves(i):
    """Paired stock and sector-average opening moves, in percent from a base of 100."""
    if i == len(DAYS) - 1:
        return ((3, 0.2), (3, 2.6), (-3, -0.5), (3, 0.7))
    # Periodic backgrounds and sparse excursions avoid any dependence on a random seed.
    steady = {5: 2.4, 21: 2.95, 43: 3.46, 33: -2.54}
    fall = {2: -2.8, 25: -2.31, 39: -3.1, 54: -2.9, 31: 3.2}
    moves = (
        steady.get(i, (i * 11 % 31 - 15) * 0.045 + (i * 7 % 13 - 6) * 0.04),
        (i * 23 % 61 - 30) * 0.133,
        fall.get(i, (i * 23 % 37 - 18) * 0.07 + (i * 5 % 11 - 5) * 0.1),
        (i * 3 % 13 - 6) * 0.2,
    )
    noise = (i * 13 % 23 - 11) * 0.07
    return tuple((round(m, 2), round(m * weight + noise, 2))
                 for m, weight in zip(moves, (0.2, 0.75, 0.55, 0.4), strict=True))


def _bars(symbol, start, base, move, count):
    prices = [round(base * (1 + move * j / (100 * count)), 6) for j in range(count + 1)]
    for j, (a, b) in enumerate(zip(prices, prices[1:])):
        end = start + STEP * (j + 1)
        yield Bar(symbol, end - STEP, end, end + timedelta(seconds=2), a, max(a, b), min(a, b), b, 100, SOURCE)


def opening(day: date) -> Snapshot:
    i = DAYS.index(day)
    start = datetime.combine(day, time(9, 15), IST)
    stocks = []
    for main, sector, (move, peer) in zip(NAMES, _SECTORS, _moves(i), strict=True):
        for j, change in enumerate((move, peer - 0.1, peer, peer + 0.1)):
            symbol = f"{main}_{j}" if j else main
            eligible = _eligible(symbol, day)
            status = "eligible" if eligible else "unknown"
            stocks.append(Stock(Instrument(symbol, NAMES.get(symbol, symbol), sector, "underlying", start, SOURCE),
                                Eligibility(symbol, status, start, start + timedelta(hours=7), start, SOURCE),
                                tuple(_bars(symbol, start, 100, change, 3)) if eligible else ()))
    return Snapshot(start + timedelta(minutes=16), tuple(stocks), start, SOURCE, frozenset())


def later(day: date) -> tuple[Bar, ...]:
    """Artificial 09:35–10:05 outcomes. Never supply an outcome for today's observation."""
    if day == _TODAY:
        return ()
    i = DAYS.index(day)
    start = datetime.combine(day, time(9, 35), IST)
    rows = []
    for j, (symbol, (move, _)) in enumerate(zip(NAMES, _moves(i), strict=True)):
        if not _eligible(symbol, day):
            continue
        follow = (-0.65, 0.12, 0.8)[(i + j) % 3]
        rows.extend(_bars(symbol, start, 100 + move, follow, 6))
    return tuple(rows)
