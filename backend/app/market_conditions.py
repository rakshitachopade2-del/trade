"""Opening observations at the pullback review cutoff. No returns after that cutoff."""

from dataclasses import dataclass
from datetime import datetime, time
from decimal import Decimal
from math import isfinite
from statistics import mean

from . import sector_pullback as selector
from .loader import IST
from .models import Bar, Instrument
from .relative_moves import close_return_pct

RULE = "opening-conditions-v1"
EMPTY_PATH = [None] * 4


@dataclass(frozen=True, slots=True)
class PriorClose:
    symbol: str
    end: datetime
    available_at: datetime
    price: float
    source: str


@dataclass(frozen=True, slots=True)
class References:
    benchmark: Instrument
    bars: tuple[Bar, ...]
    prior_end: datetime | None  # Independently supplied end of the preceding regular session.
    closes: tuple[PriorClose, ...]


def _price(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def _first(rows, as_of):
    """Later revisions cannot change the original observation. Conflicting first versions are unknown."""
    seen = [row for row in rows if row.available_at <= as_of]
    if not seen:
        return None
    first = min(seen, key=lambda r: r.available_at)
    return first if all(r == first for r in seen if r.available_at == first.available_at) else None


def _index_bars(refs, opening, as_of):
    instrument = refs.benchmark
    if (instrument.kind != "benchmark" or not instrument.symbol or not instrument.source
            or instrument.available_at > as_of):
        return ()
    rows = []
    for i in range(3):
        start = opening + i * selector.STEP
        b = _first((r for r in refs.bars if r.symbol == instrument.symbol and r.bar_start == start
                    and r.bar_end <= as_of), as_of)
        if (not b or not b.source or b.bar_end != start + selector.STEP or b.bar_end > b.available_at
                or not all(_price(v) for v in (b.open, b.close, b.high, b.low))
                or not b.low <= b.open <= b.high or not b.low <= b.close <= b.high):
            return ()
        rows.append(b)
    return tuple(rows)


def _gap(refs, bars, as_of):
    result = dict(opening_gap_pct=None, gap_state="unknown", prior_source=None, prior_available_at=None)
    end = refs.prior_end
    if not bars or not end or end.utcoffset() is None or end.astimezone(IST).date() >= as_of.date():
        return result
    prior = _first((p for p in refs.closes if p.symbol == bars[0].symbol and p.end == end), as_of)
    if not prior or not prior.source or prior.available_at < end or not _price(prior.price):
        return result
    opening = bars[0].open
    gap = close_return_pct(prior.price, opening)
    # State compares the latest close with the original gap. A wick is not a fill.
    if abs(gap) < 1:
        state = "small"
    elif gap * close_return_pct(prior.price, bars[-1].close) <= 0:
        state = "filled"
    else:
        change = gap * close_return_pct(opening, bars[-1].close)
        state = "extended" if change > 0 else "partial_fade" if change < 0 else "unchanged"
    return dict(opening_gap_pct=float(gap), gap_state=state, prior_source=prior.source,
                prior_available_at=prior.available_at.isoformat())


def _path(bars):
    return (Decimal(0), *(close_return_pct(bars[0].open, b.close) for b in bars))


def _market(refs, bars, stamp):
    details = _gap(refs, bars, stamp)
    if not bars:
        return dict(details, direction="unknown", move_pct=None, range_pct=None, high_range=None,
                    path_pct=EMPTY_PATH.copy(), efficiency=None, source=None, receipts=[])
    path = _path(bars)
    travel = sum(abs(a - b) for a, b in zip(path, path[1:]))
    net = path[-1]
    efficiency = abs(net) / travel if travel else Decimal(0)
    high = max(Decimal(str(b.high)) for b in bars)
    low = min(Decimal(str(b.low)) for b in bars)
    span = 100 * (high - low) / Decimal(str(bars[0].open))
    if abs(net) >= Decimal("0.4") and efficiency >= Decimal("0.65"):
        direction = "uptrend" if net > 0 else "downtrend"
    elif abs(net) <= Decimal("0.2"):
        direction = "sideways" if span <= Decimal("0.5") else "choppy"
    else:
        direction = "mixed"
    return dict(details, direction=direction, move_pct=float(net), range_pct=float(span),
                high_range=span >= 1, path_pct=list(map(float, path)), efficiency=float(efficiency),
                source=refs.benchmark.source, receipts=[b.available_at.isoformat() for b in bars])


def _pattern(move, peers, aligned, index):
    peer = mean(peers)
    if abs(move - peer) >= 1 and abs(move) >= Decimal("0.5") and move * (move - peer) > 0:
        return "stock_outlier"
    if index is None:
        return "unknown"
    if abs(peer) >= Decimal("0.5") and move * peer > 0 and aligned * 3 >= len(peers) * 2:
        if abs(peer - index) >= Decimal("0.5"):
            return "sector"
        if peer * index > 0 and abs(index) >= Decimal("0.4"):
            return "market"
    return "mixed"


def classify(decision: selector.Review, refs: References):
    """Only the published review and point-in-time references enter this calculation."""
    initial, current = decision.shortlist, decision.snapshot
    if decision != selector.review(initial, current):
        raise ValueError("Inconsistent pullback review.")
    stamp = current.as_of.astimezone(IST)
    opening = datetime.combine(stamp.date(), time(9, 15), IST)
    earlier = selector._verified(initial.snapshot, 2)
    latest = selector._verified(current, 3)
    if refs.benchmark.symbol in earlier or refs.benchmark.symbol in latest:
        raise ValueError("The benchmark cannot be a stock in the comparison.")
    benchmark = _index_bars(refs, opening, stamp)
    market = _market(refs, benchmark, stamp)
    index = _path(benchmark)[-1] if benchmark else None
    stable = {symbol: stock for symbol, stock in latest.items() if symbol in earlier
              and earlier[symbol].instrument == stock.instrument and earlier[symbol].listing == stock.listing
              and earlier[symbol].bars == stock.bars[:2]}
    paths = {symbol: _path(stock.bars) for symbol, stock in stable.items()}
    selected = {pick.symbol: pick for pick in initial.picks}
    rows = []
    for symbol, stock in sorted(stable.items()):
        sector = stock.instrument.sector
        path = paths[symbol]
        others = sorted(s for s, item in earlier.items() if item.instrument.sector == sector and s != symbol)
        usable = [p for p in others if p in paths]
        row = dict(symbol=symbol, sector=sector, move_pct=float(path[-1]), path_pct=list(map(float, path)),
                   selected=symbol in selected, confirmed=symbol in decision.confirmed,
                   peer_count=len(usable), peer_move_pct=None, gap_pp=None, initial_gap_pp=None,
                   peer_path_pct=EMPTY_PATH.copy(), peers_aligned=None, driver="unknown",
                   price_source=stock.bars[-1].source, available_at=stock.bars[-1].available_at.isoformat(),
                   **_gap(refs, stock.bars, stamp))
        if len(others) >= 3 and len(usable) == len(others):
            # Never substitute a newly available peer for a missing frozen peer.
            peer_path = [mean(column) for column in zip(*(paths[s] for s in others))]
            peers = [paths[s][-1] for s in others]
            aligned = sum(change * peer_path[-1] > 0 and abs(change) >= Decimal("0.25") for change in peers)
            row.update(peer_path_pct=list(map(float, peer_path)), peer_move_pct=float(peer_path[-1]),
                       gap_pp=float(path[-1] - peer_path[-1]), initial_gap_pp=float(path[2] - peer_path[2]),
                       peers_aligned=aligned, driver=_pattern(path[-1], peers, aligned, index))
        rows.append(row)
    prior_sources = {r["prior_source"] for r in [market, *rows] if r["prior_source"]}
    return dict(rule=RULE, selector=initial.version, as_of=stamp.isoformat(),
                selected_at=initial.snapshot.as_of.isoformat(), benchmark=refs.benchmark.symbol,
                prior_end=refs.prior_end.isoformat() if prior_sources else None,
                sources=sorted({current.actions_source, *(s.instrument.source for s in stable.values()),
                                *(s.listing.source for s in stable.values()),
                                *prior_sources, *([market["source"]] if benchmark else []),
                                *(b.source for s in stable.values() for b in s.bars), *(b.source for b in benchmark)}),
                unavailable=sorted(set(earlier) - set(stable)), market=market, stocks=rows)
