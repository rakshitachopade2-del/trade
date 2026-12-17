"""Synthetic opening snapshots only. No exchange, broker, saved ledger or future returns."""

from datetime import date, datetime, time, timedelta

from .loader import IST
from .models import Bar, Eligibility, Instrument
from .sector_pullback import STEP, Review, Snapshot, Stock, freeze, review

SOURCE = "SYNTHETIC · fictional opening conditions, prices and listings"
_FLAT = (100, 100, 100)
_UP = (100.2, 100.5, 100.8)
_DOWN = (99.8, 99.5, 99.2)
_QUIET = (100.1, 99.95, 100.05)
_WIDE = (101, 99, 100)
_TURN = (101, 103, 102)

# Fictional closes at 09:20, 09:25 and 09:30 IST. Every opening price is 100.
# Columns are the index, A peers, A0, B peers and B0. The index never votes as a peer.
_PATHS = {
    "uptrend":      (_UP, _UP, (101, 103, 101), _UP, (101, 102.2, 102.9)),
    "downtrend":    (_DOWN, _DOWN, (99, 97, 99), _DOWN, (99, 97.8, 97.1)),
    "sideways":     (_QUIET, _QUIET, _QUIET, _QUIET, _QUIET),
    "volatile":     (_WIDE, _WIDE, _WIDE, _WIDE, _WIDE),
    "sector":       (_FLAT, (100.5, 101, 101.1), (101, 102.8, 101.2), _FLAT, _FLAT),
    "reversal":     (_FLAT, _FLAT, _TURN, _FLAT, (99, 98, 97.5)),
    "continuation": (_FLAT, _FLAT, (101, 103, 103.5), _FLAT, (99, 98, 98.5)),
    "gap_fade":     (_FLAT, _FLAT, (99, 98.5, 99), _FLAT, _FLAT),
    "gap_fill":     ((99.8, 99.5, 99), _FLAT, (99, 97.5, 98), _FLAT, _FLAT),
    "missing":      ((), _FLAT, _TURN, _FLAT, _FLAT),
}
CASES = tuple(_PATHS)


def _bars(symbol, opening, closes):
    bars = []
    previous = 100
    for i, close in enumerate(closes):
        start = opening + i * STEP
        end = start + STEP
        bars.append(Bar(symbol, start, end, end + timedelta(seconds=2), previous,
                        max(previous, close), min(previous, close), close, 100, SOURCE))
        previous = close
    return tuple(bars)


def example(case: str, day: date) -> tuple[Review, Instrument, tuple[Bar, ...], dict[str, float]]:
    """Return one fictional review, its independent benchmark and synthetic prior references."""
    if case not in _PATHS:
        raise ValueError("Unknown synthetic opening case.")
    opening = datetime.combine(day, time(9, 15), IST)
    index, peers_a, a0, peers_b, b0 = _PATHS[case]
    benchmark = Instrument("DEMO_INDEX", "Fictional index", "", "benchmark", opening, SOURCE)

    def snapshot(count):
        stocks = []
        for sector, peers, focal in (("A", peers_a, a0), ("B", peers_b, b0)):
            for i in range(4):
                name = f"DEMO_{sector}{i}"
                instrument = Instrument(name, name, sector, "underlying", opening, SOURCE)
                listing = Eligibility(name, "eligible", opening, None, opening, SOURCE)
                bars = _bars(name, opening, (focal if i == 0 else peers)[:count])
                stocks.append(Stock(instrument, listing, bars))
        return Snapshot(opening + count * STEP + timedelta(minutes=1), tuple(stocks), opening, SOURCE, frozenset())

    initial = freeze(snapshot(2))
    decision = review(initial, snapshot(3))
    prior = {s.instrument.symbol: 100.0 for s in decision.snapshot.stocks}
    prior[benchmark.symbol] = 100.0
    if case in ("gap_fade", "gap_fill"):
        prior["DEMO_A0"] = 98.0
    if case == "gap_fill":
        prior[benchmark.symbol] = 99.0
    return decision, benchmark, _bars(benchmark.symbol, opening, index), {} if case == "missing" else prior
