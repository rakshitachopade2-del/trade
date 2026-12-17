"""Independent, fixed screens for paper research on verified cash-stock candles."""

from collections import defaultdict
from datetime import time
from decimal import Decimal

from .ideas.evidence import bollinger, cutler_rsi
from .opening_moves import comparisons
from .relative_moves import THRESHOLD_PP, close_return_pct

PERIODS = ("opening", "next", "later")
METHODS = {
    "levels": ("Support & resistance", "Test a bounce while approaching the nearest prior high or low from inside the outer quarter of that range. Closest first."),
    "rsi": ("RSI alone", "Test a reversal at Cutler RSI(14) of 30 or lower, or 70 or higher. Most extreme first."),
    "bands": ("Bollinger alone", "Test a reversal at or outside a 20-close band two standard deviations from the mean. Furthest relative to band width first."),
    "levels_rsi": ("Levels + RSI", "Require both the level and RSI to point to the same bounce. Closest to the level first."),
    "levels_bands": ("Levels + Bollinger", "Require both the level and band to point to the same bounce. Closest to the level first."),
    "confluence": ("Levels + Bollinger + RSI", "All three must agree on the bounce. Closest to the level first."),
    "sector_follow": ("Follow the sector gap", "Follow the sign of a gap of at least 1 percentage point versus three or more other sector stocks since the open. Largest absolute gap first."),
    "sector_fade": ("Fade the sector gap", "Test a reversal on the same sector outliers. Largest absolute gap first."),
    "range": ("Opening range break", "After 09:30, follow a close outside the first 15 minutes’ high or low. Largest percentage beyond the range first."),
}


def period_at(end):
    if end.time() <= time(9, 30):
        return "opening"
    return "next" if end.time() <= time(10) else "later"


def level_test(prior, price, previous):
    if not prior:
        return None
    low = Decimal(str(min(r[4] for r in prior)))
    high = Decimal(str(max(r[3] for r in prior)))
    last = Decimal(str(price))
    if low == high or not low <= last <= high:
        return None
    support = last - low <= high - last
    distance = min(last - low, high - last)
    if 4 * distance > high - low or (price >= previous if support else price <= previous):
        return None
    level = low if support else high
    side = "support" if support else "resistance"
    return (1 if support else -1, distance / (high - low), f"Approaching prior {side} at ₹{level:.2f}")


def rank_screens(stocks):
    """Do not accept future price outcomes, model votes or later news in any screen."""
    metrics = comparisons(stocks)
    candidates = defaultdict(list)
    for symbol, stock in stocks.items():
        rows, prior = stock["rows"], stock["prior"]
        if not rows[-1][6]:
            continue
        price = rows[-1][5]
        # Use a verified previous session to warm indicators before 20 closes today.
        closes = [r[5] for r in (prior[-20:] + rows)[-20:]]
        rsi, band = cutler_rsi(closes), bollinger(closes)
        rsi_side = 0 if rsi is None else (1 if rsi <= 30 else -1 if rsi >= 70 else 0)
        band_side = 0
        if band and band["upper"] > band["lower"]:
            band_side = 1 if price <= band["lower"] else -1 if price >= band["upper"] else 0
        level = level_test(prior, price, rows[-2][5] if len(rows) > 1 else rows[0][2])
        metric = metrics[symbol]
        gap = metric["sector_excess_pp"]

        def add(method, sign, priority, why):
            candidates[method].append((priority, symbol, dict(
                symbol=symbol, method=method, direction="long" if sign > 0 else "short",
                reason=why + ".", close=price, rsi=rsi, bands=band,
                prior_closes_used=min(len(prior), max(0, 20 - len(rows))),
                sector_gap_pp=float(gap) if gap is not None else None,
                sector=stock["sector"], other_stocks=metric["sector_peer_count"])))

        if rsi_side:
            rsi_text = f"RSI {rsi:.1f}"
            add("rsi", rsi_side, -abs(rsi - 50), rsi_text)
        if band_side:
            edge = "lower" if band_side > 0 else "upper"
            band_text = f"₹{price:.2f} at or beyond the {edge} band of ₹{band[edge]:.2f}"
            add("bands", band_side, -abs(price - band["middle"]) / (band["upper"] - band["lower"]), band_text)
        if level:
            side, distance, description = level
            add("levels", side, distance, description)
            if side == rsi_side:
                add("levels_rsi", side, distance, f"{description} · {rsi_text}")
            if side == band_side:
                add("levels_bands", side, distance, f"{description} · {band_text}")
                if side == rsi_side:
                    add("confluence", side, distance, f"{description} · {band_text} · {rsi_text}")
        if gap is not None and abs(gap) >= THRESHOLD_PP:
            side = 1 if gap > 0 else -1
            why = f"{gap:+.2f} pp versus {metric['sector_peer_count']} other {stock['sector']} stocks since open"
            add("sector_follow", side, -abs(gap), f"Follow {why}")
            add("sector_fade", -side, -abs(gap), f"Fade {why}")
        if len(rows) > 3:
            high, low = max(x[3] for x in rows[:3]), min(x[4] for x in rows[:3])
            if price > high or price < low:
                boundary = high if price > high else low
                move = close_return_pct(boundary, price)
                edge = "high" if price > high else "low"
                add("range", 1 if price > high else -1, -abs(move),
                    f"{move:+.2f}% beyond the first 15 minutes’ {edge} of ₹{boundary:.2f}")

    return [dict(record, rank=rank) for method in METHODS
            for rank, (_, _, record) in enumerate(sorted(candidates[method])[:5], 1)]
