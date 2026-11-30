"""Peer-relative approaches to a price level used by both the archive and live desk."""

from decimal import Decimal
from statistics import mean

from .chart_patterns import chart_priority

RULE_VERSION = "peer-relative-level-approach-v1"
THRESHOLD_PP = Decimal("1")
MIN_PEERS = 3
RETURN_BARS = 6


def close_return_pct(first, last):
    start, end = Decimal(str(first)), Decimal(str(last))
    return 100 * (end - start) / start


def validated_changes(returns):
    values = {name: Decimal(str(returns[name])) for name in sorted(returns)}
    if any(not value.is_finite() for value in values.values()):
        raise ValueError("A peer return must be finite")
    return values


def compare_peers(values, symbol):
    peers = [name for name in values if name != symbol]
    stock = values.get(symbol)
    benchmark = mean(values[name] for name in peers) if len(peers) >= MIN_PEERS else None
    gap = stock - benchmark if stock is not None and benchmark is not None else None
    return stock, benchmark, gap, peers


def large_peer_moves(returns, limit=5):
    """Largest verified differences regardless of level, direction or candidacy."""
    values = validated_changes(returns)
    selected = []
    for name in values:
        stock, benchmark, gap, peers = compare_peers(values, name)
        if gap is not None and abs(gap) >= THRESHOLD_PP:
            row = {"symbol": name, "stock_return_pct": float(stock), "benchmark_return_pct": float(benchmark),
                   "excess_pp": float(gap), "peer_count": len(peers)}
            selected.append((abs(gap), row))
    selected.sort(key=lambda item: (-item[0], item[1]["symbol"]))
    return [row for _, row in selected[:limit]]


def peer_rankings(ranked, returns):
    """Annotate valid level candidates and return a second, relative-move ranking.

    The caller supplies only eligible, price-qualified 30-minute returns available
    at the same cutoff. Values are percentage changes. A symbol is always excluded
    from its own equal-weight reference, even when it is the top-ranked chart.
    """
    values = validated_changes(returns)
    levels, relative = [], []
    for candidate in ranked:
        symbol = candidate["symbol"]
        stock_return, peer_return, gap, peers = compare_peers(values, symbol)
        row = {**candidate, "stock_return_pct": float(stock_return) if stock_return is not None else None,
               "peer_return_pct": float(peer_return) if peer_return is not None else None,
               "relative_move_pp": float(gap) if gap is not None else None,
               "peer_count": len(peers), "peer_symbols": peers}
        levels.append(row)
        if gap is None:
            continue
        directional_gap = -gap if candidate["direction"] == "support" else gap
        if directional_gap >= THRESHOLD_PP:
            reason = (f"The stock moved {stock_return:+.2f}% in 30 minutes. Its {len(peers)} peers "
                      f"averaged {peer_return:+.2f}%, a difference of {gap:+.2f} percentage points.")
            relative.append((directional_gap, {**row, "reasons": [reason, *row.get("reasons", [])]}))
    relative.sort(key=lambda item: (-item[0], chart_priority(item[1])))
    return levels, [{**row, "rank": n} for n, (_, row) in enumerate(relative, start=1)]


def qualify_relative(ranked, returns):
    return peer_rankings(ranked, returns)[1]
