"""Synthetic chart-review exercise. No market inputs, later bars or returns.

Regenerate from the repository root with
.venv/bin/python -B -m backend.app.review_fixtures > frontend/src/reviewFixtures.json
"""

from datetime import datetime, timedelta
import json
from random import Random

from .chart_patterns import chart_priority, chart_setup
from .loader import IST

SOURCE = "SYNTHETIC · Fictional options roster, previous ranges and five-minute closes"
VERSION = "blind-chart-review-v1"
RULE = "cash-level-review-live-v2"
OPEN = datetime(2026, 10, 30, 9, 15, tzinfo=IST)
STEP = timedelta(minutes=5)
ENDS = tuple(OPEN + i * STEP for i in range(1, 21))
RECEIPTS = tuple(end + timedelta(seconds=30) for end in ENDS)
AS_OF = ENDS[-1] + timedelta(minutes=1)

# Minimum final distance and backward drift in percent of the prior range.
# Each pool mixes sideways paths, gradual approaches and late sharp moves.
SHAPES = ((3, 0), (6, 2), (8, 1), (11, 0), (14, 0), (16, 1), (18, 2), (23, 0))
SEEDS = (4, 35, 8, 21)


def _pool(index, seed):
    """Both orderings use the same fictional stocks, eligible as of OPEN."""
    rng = Random(seed)
    profiles = list(enumerate(SHAPES))
    rng.shuffle(profiles)
    charts, candidates = [], []
    for offset, (position, (gap, drift)) in enumerate(profiles):
        symbol = f"DEMO_{index * len(profiles) + offset + 1:02d}"
        low = rng.randint(110, 740)
        width = round(low * rng.randint(3, 6) / 100)
        high = low + width
        sign = 1 if (position + seed) % 2 else -1
        level = low if sign > 0 else high
        # Work back from the review close, never from an outcome.
        path = [gap + rng.randint(0, 1)]
        last_step = rng.randint(10, 18) if drift == 2 else rng.randint(1, 7)
        path.append(path[0] + last_step)
        while len(path) < len(ENDS):
            path.append(max(1, path[-1] + rng.randint(-6, 6) + drift))
        closes = [round(level + sign * width * distance / 100, 2) for distance in reversed(path)]
        setup = chart_setup(high, low, closes)
        if not setup or setup["level"] != level:
            raise ValueError("Ineligible synthetic chart")
        candidates.append(dict(setup, symbol=symbol))
        charts.append(dict(symbol=symbol, closes=closes, level=level, direction=setup["direction"],
                           high=high, low=low))

    def top(key):
        return [row["symbol"] for row in sorted(candidates, key=key)[:5]]

    return dict(charts=charts, desk=top(chart_priority),
                distance=top(lambda row: (row["distance_fraction"], row["symbol"])))


def exercise():
    if (len(ENDS) != 20 or ENDS != tuple(OPEN + i * STEP for i in range(1, 21))
            or not all(end <= seen <= AS_OF for end, seen in zip(ENDS, RECEIPTS, strict=True))):
        raise ValueError("Incomplete or unavailable five-minute history")
    return dict(mode="synthetic", source=SOURCE, version=VERSION, rule=RULE, as_of=AS_OF.isoformat(),
                ends=[t.isoformat() for t in ENDS], available_at=[t.isoformat() for t in RECEIPTS],
                rounds=[_pool(index, seed) for index, seed in enumerate(SEEDS)])


def render():
    """Keep one chart per line to make fixture changes reviewable."""
    data = exercise()
    pools = data.pop("rounds")
    lines = ["{"]
    for key, value in data.items():
        lines.append(f'  "{key}": {json.dumps(value, ensure_ascii=False)},')
    lines.append('  "rounds": [')
    for i, pool in enumerate(pools):
        lines.append('    {"charts": [')
        lines.append(",\n".join("      " + json.dumps(chart, allow_nan=False) for chart in pool["charts"]))
        lines.append(f'    ], "desk": {json.dumps(pool["desk"])}, "distance": {json.dumps(pool["distance"])}}}'
                     + ("," if i + 1 < len(pools) else ""))
    return "\n".join([*lines, "  ]", "}", ""])


if __name__ == "__main__":
    print(render(), end="")
