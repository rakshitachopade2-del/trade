"""Offline selection rule. No feed, persistence, order logic or outcome access.

Inputs are complete point-in-time snapshots of a verified, dated universe.
Missing or late evidence invalidates the comparison instead of changing peers.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from math import isfinite

from .loader import IST
from .models import Bar, Eligibility, Instrument
from .relative_moves import close_return_pct, compare_peers

VERSION = "opening-sector-pullback-v1"
STEP = timedelta(minutes=5)


@dataclass(frozen=True, slots=True)
class Stock:
    instrument: Instrument
    listing: Eligibility
    bars: tuple[Bar, ...]


@dataclass(frozen=True, slots=True)
class Snapshot:
    as_of: datetime  # Actual commitment time in a future prospective implementation.
    stocks: tuple[Stock, ...]
    actions_at: datetime
    actions_source: str
    ex_dates: frozenset[str]  # Symbols with an ex-date on this session.


@dataclass(frozen=True, slots=True)
class Pick:
    symbol: str
    peers: tuple[str, ...]
    gap_pp: Decimal


@dataclass(frozen=True, slots=True)
class Shortlist:
    snapshot: Snapshot
    picks: tuple[Pick, ...]
    version: str = VERSION
    comparable_stocks: int = 0


@dataclass(frozen=True, slots=True)
class Review:
    shortlist: Shortlist
    snapshot: Snapshot
    gaps_pp: tuple[Decimal, ...]  # Aligned to original ranks, including skipped stocks.
    confirmed: tuple[str, ...]


def _open(stamp):
    if stamp.utcoffset() is None:
        raise ValueError("The snapshot needs a timezone.")
    return stamp.astimezone(IST).replace(hour=9, minute=15, second=0, microsecond=0)


def _verified(snapshot, count):
    opening = _open(snapshot.as_of)
    end = opening + count * STEP
    if not end <= snapshot.as_of < end + STEP or snapshot.as_of > opening + timedelta(minutes=19):
        raise ValueError("Outside the selection or confirmation deadline.")
    if (not snapshot.actions_source or _open(snapshot.actions_at) != opening
            or snapshot.actions_at > snapshot.as_of or not snapshot.stocks):
        raise ValueError("Missing universe or ex-date evidence.")
    seen = set()
    stocks = {}
    for stock in snapshot.stocks:
        info, listing = stock.instrument, stock.listing
        name = info.symbol
        if not name or name in seen or name != listing.symbol:
            raise ValueError("Invalid or duplicate stock identity.")
        seen.add(name)
        if (not info.source or not listing.source or info.available_at > snapshot.as_of
                or listing.available_at > snapshot.as_of):
            raise ValueError("Unverified point-in-time membership.")
        if (info.kind != "underlying" or info.sector.strip().casefold() in {"", "unknown"} or name in snapshot.ex_dates
                or listing.status != "eligible" or listing.effective_from > opening
                or (listing.effective_to is not None and listing.effective_to <= snapshot.as_of)):
            continue
        if len(stock.bars) != count:
            raise ValueError("Incomplete opening price history.")
        for i, bar in enumerate(stock.bars):
            if (bar.symbol != name or not bar.source or bar.bar_start != opening + i * STEP
                    or bar.bar_end != bar.bar_start + STEP or not bar.bar_end <= bar.available_at <= snapshot.as_of
                    or not all(isfinite(v) and v > 0 for v in (bar.open, bar.high, bar.low, bar.close))
                    or not bar.low <= bar.open <= bar.high or not bar.low <= bar.close <= bar.high
                    or bar.volume <= 0):
                raise ValueError("Missing, late or invalid opening candle.")
        stocks[name] = stock
    return stocks


def _change(stock):
    return close_return_pct(stock.bars[0].open, stock.bars[-1].close)


def freeze(snapshot: Snapshot) -> Shortlist:
    """Rank after two completed bars. Freeze at most one name per broad sector."""
    groups = defaultdict(dict)
    for name, stock in sorted(_verified(snapshot, 2).items()):
        groups[stock.instrument.sector][name] = _change(stock)
    winners = []
    for moves in groups.values():
        candidates = []
        for name, move in moves.items():
            _, _, gap, peers = compare_peers(moves, name)
            if gap is not None and len(peers) >= 3 and abs(gap) >= 1 and move * gap > 0:
                candidates.append(Pick(name, tuple(peers), gap))
        if candidates:
            winners.append(min(candidates, key=lambda p: (-abs(p.gap_pp), p.symbol)))
    winners.sort(key=lambda p: (-abs(p.gap_pp), p.symbol))
    comparable = sum(len(moves) for moves in groups.values() if len(moves) >= 4)
    return Shortlist(snapshot, tuple(winners[:5]), comparable_stocks=comparable)


def review(shortlist: Shortlist, snapshot: Snapshot) -> Review:
    """Require both the stock and its gap to turn, without crossing the peer mean."""
    if _open(shortlist.snapshot.as_of) != _open(snapshot.as_of) or shortlist != freeze(shortlist.snapshot):
        raise ValueError("Mismatched session or changed shortlist.")
    earlier = _verified(shortlist.snapshot, 2)
    latest = _verified(snapshot, 3)
    confirmed, gaps = [], []
    for pick in shortlist.picks:
        moves = {}
        for name in (pick.symbol, *pick.peers):
            old, new = earlier[name], latest.get(name)
            if (not new or old.instrument != new.instrument or old.listing != new.listing
                    or old.bars != new.bars[:2]):
                raise ValueError("Frozen member or earlier candle changed.")
            moves[name] = _change(new)
        _, _, gap, _ = compare_peers(moves, pick.symbol)
        gaps.append(gap)
        own_change = moves[pick.symbol] - _change(earlier[pick.symbol])
        if own_change * pick.gap_pp < 0 and gap * pick.gap_pp > 0 and abs(gap) < abs(pick.gap_pp):
            confirmed.append(pick.symbol)
    return Review(shortlist, snapshot, tuple(gaps), tuple(confirmed))
