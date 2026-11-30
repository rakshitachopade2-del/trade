"""Underlying-price features for a five-minute review shortlist."""

import math
from collections.abc import Sequence
from decimal import Decimal
from itertools import pairwise
from statistics import mean, pstdev


def chart_priority(setup):
    return (setup["distance_bucket"], not setup["bb_confirmed"], not setup["rsi_confirmed"],
            setup["distance_fraction"], setup["symbol"])


def chart_setup(previous_high: float, previous_low: float, closes: Sequence[float]) -> dict | None:
    """Use the last 20 consecutive, available closes of the current session.

    The caller supplies the preceding session's high/low and enforces bar time,
    session boundaries, continuity and data availability before calling.
    """
    window = closes[-20:]
    if any(not math.isfinite(price) or price <= 0 for price in (previous_high, previous_low, *window)):
        raise ValueError("Levels and closes must be finite positive prices.")
    if previous_high < previous_low:
        raise ValueError("Previous high must be at least the previous low.")
    if len(window) < 20 or previous_high == previous_low:
        return None

    previous, close = window[-2:]
    if not previous_low <= close <= previous_high:
        return None
    # Use decimal prices for exact 10%, 20% and 25% range boundaries.
    low, high, price = (Decimal(str(value)) for value in (previous_low, previous_high, close))
    low_gap, high_gap = price - low, high - price
    at_support = low_gap <= high_gap
    approaching = close < previous if at_support else close > previous
    gap = min(low_gap, high_gap)
    width = high - low
    if not approaching or 4 * gap > width:
        return None

    midpoint = mean(window)
    band_width = 2 * pstdev(window)
    lower_band, upper_band = midpoint - band_width, midpoint + band_width
    if not all(math.isfinite(value) for value in (lower_band, upper_band)):
        raise ValueError("Bollinger Bands exceed the supported numeric range.")

    # Cutler RSI uses equally weighted gains and losses from the last 14 changes.
    changes = [current - prior for prior, current in pairwise(window[-15:])]
    mean_gain = mean(max(change, 0) for change in changes)
    mean_loss = mean(max(-change, 0) for change in changes)
    total_change = mean_gain + mean_loss
    rsi = 100 * (mean_gain / total_change) if total_change else 50.0

    return {
        "direction": "support" if at_support else "resistance",
        "level": previous_low if at_support else previous_high,
        "distance_fraction": float(gap / width),
        "distance_bucket": int(10 * gap // width),
        "bb_confirmed": close <= lower_band if at_support else close >= upper_band,
        "rsi_confirmed": rsi <= 30 if at_support else rsi >= 70,
        "rsi": rsi,
        "lower_band": lower_band,
        "upper_band": upper_band,
    }
