"""Synthetic, fictional inputs for the ideas tests. Not market data."""

from datetime import date, datetime, timedelta

from backend.app.loader import IST

DAY = date(2026, 12, 4)  # A Friday trading session.


def at(hour, minute, day=DAY):
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST)


def weekdays_before(day, count):
    out, d = [], day
    while len(out) < count:
        d -= timedelta(days=1)
        if d.weekday() < 5:
            out.append(d)
    return sorted(out)


def daily_bars(count=60, start=100.0, step=0.5, spread=2.0, volume=1_000_000, day=DAY):
    """A steady fictional trend: each close moves by `step`, each range is `spread` wide."""
    bars = []
    for i, d in enumerate(weekdays_before(day, count)):
        close = start + step * i
        bars.append({"date": d, "open": close - step / 2, "high": close + spread / 2, "low": close - spread / 2,
                     "close": close, "volume": volume, "available_at": f"{d.isoformat()}T15:31:00+05:30"})
    return bars


def intraday(closes, day=DAY, volume=10_000, delay_seconds=40):
    """Five-minute bars from 09:15, one per close; each available `delay_seconds` after its end."""
    out, previous = [], closes[0]
    for i, close in enumerate(closes):
        start = at(9, 15, day) + timedelta(minutes=5 * i)
        end = start + timedelta(minutes=5)
        out.append({"bar_start": start.isoformat(), "bar_end": end.isoformat(), "open": previous,
                    "high": max(previous, close) + 0.1, "low": min(previous, close) - 0.1, "close": close,
                    "volume": volume, "available_at": (end + timedelta(seconds=delay_seconds)).isoformat()})
        previous = close
    return out


def notice(symbol, status, event_date, available_at, key=None):
    return {"key": key or f"{symbol}-{status}-{event_date}", "symbol": symbol, "status": status,
            "event_date": event_date, "title": "Fictional quarterly results notice", "source": "Fictional source",
            "source_url": "https://example.test/notice", "period": "2026-09-30", "available_at": available_at}


def outlier(symbol, excess_pp, news_kind="no_match", coverage="complete"):
    return {"symbol": symbol, "excess_pp": excess_pp, "stock_return_pct": excess_pp, "benchmark_return_pct": 0.0,
            "catalyst": {"coverage_status": coverage, "status": "no_match", "rule_version": "fictional",
                         "move_end": at(10, 0).isoformat(), "news_context": {"kind": news_kind, "label": news_kind}}}


def level_row(symbol, direction, level):
    return {"symbol": symbol, "direction": direction, "level": level}


def scan(cutoff, *, outliers=(), ranked=(), coverage=None, symbols=("AAA", "BBB", "CCC")):
    return {"as_of": (cutoff + timedelta(minutes=2)).isoformat(), "bar_end": cutoff.isoformat(),
            "coverage": coverage or {s: "outside_rule" for s in symbols}, "ranked": list(ranked),
            "relative_moves": {"benchmark_name": "Fictional peers", "ranked": [], "market_outliers": list(outliers),
                               "market": {"status": "observed", "name": "NSE:NIFTY 50", "return_pct": 0.1,
                                          "period_start": (cutoff - timedelta(minutes=30)).isoformat(),
                                          "bar_end": cutoff.isoformat(), "available_at": cutoff.isoformat(),
                                          "source": "Fictional index feed"}}}
