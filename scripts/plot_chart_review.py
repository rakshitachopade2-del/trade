"""Plot the first ranked chart in a blind or scored historical trial. Requires matplotlib."""

import argparse
import csv
import hashlib
import json
import math
from datetime import datetime, timedelta
from itertools import pairwise
from pathlib import Path
from statistics import mean, pstdev
from zoneinfo import ZoneInfo

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, MaxNLocator

IST = ZoneInfo("Asia/Kolkata")
FIVE_MINUTES = timedelta(minutes=5)
INK, MUTED, GRID = "#162f39", "#526874", "#dce4e6"
SUPPORT, RESISTANCE, BAND = "#00635e", "#944820", "#657ca9"


def local_time(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError("Timestamp must include a timezone.")
    return stamp.astimezone(IST)


def session_bars(path, symbol, cutoff, end, as_of):
    rows = []
    with path.open(newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            if row["symbol"] != symbol:
                continue
            start, finish = local_time(row["bar_start"]), local_time(row["bar_end"])
            if start.date() == cutoff.date() and finish <= end:
                if finish <= cutoff and row.get("available_at") and local_time(row["available_at"]) > as_of:
                    raise ValueError("The scan history contains a candle available after the scan.")
                rows.append((start, finish, row))
    rows.sort(key=lambda entry: entry[0])
    if not rows or rows[-1][1] != end:
        raise ValueError("The full observation window is missing from the supplied candles.")

    history = []
    result = []
    previous_end = None
    for start, finish, row in rows:
        if finish - start != FIVE_MINUTES or (previous_end and start < previous_end):
            raise ValueError("Overlapping candles or invalid five-minute interval.")
        if start != previous_end:
            history.clear()
        previous_end = finish
        values = {field: float(row[field]) for field in ("open", "high", "low", "close")}
        history.append(values["close"])
        lower = upper = rsi = float("nan")
        if len(history) >= 20:
            window = history[-20:]
            center, width = mean(window), 2 * pstdev(window)
            lower, upper = center - width, center + width
        if len(history) >= 15:
            moves = [b - a for a, b in pairwise(history[-15:])]
            total = sum(abs(move) for move in moves)
            rsi = 100 * sum(max(0, move) for move in moves) / total if total else 50
        x = (finish - cutoff).total_seconds() / 60
        result.append({**values, "x": x, "lower": lower, "upper": upper, "rsi": rsi,
                       "source": row["source"]})
    return result


def draw_panel(price, oscillator, rows, tick_values, cutoff, levels, selected_side):
    ends = [row["x"] for row in rows]
    colors = [SUPPORT if row["close"] >= row["open"] else RESISTANCE for row in rows]
    centers = [end - 2.5 for end in ends]
    price.vlines(centers, [r["low"] for r in rows], [r["high"] for r in rows], colors, linewidth=1.3)
    for x, row, color in zip(centers, rows, colors):
        price.bar(x, abs(row["close"] - row["open"]), bottom=min(row["close"], row["open"]),
                  width=3.2, color=color, edgecolor=color, linewidth=1, zorder=3)
    lower, upper = [r["lower"] for r in rows], [r["upper"] for r in rows]
    price.fill_between(ends, lower, upper, color=BAND, alpha=0.08)
    price.plot(ends, lower, color=BAND, linewidth=1)
    price.plot(ends, upper, color=BAND, linewidth=1)
    for side, level in levels.items():
        color = SUPPORT if side == "support" else RESISTANCE
        price.axhline(level, color=color, linestyle="--", linewidth=1.6 if side == selected_side else 0.85)
    oscillator.plot(ends, [r["rsi"] for r in rows], color="#614973", linewidth=1.8)
    for threshold in (30, 70):
        oscillator.axhline(threshold, color=MUTED, linewidth=0.8, linestyle=":")
    oscillator.set(ylim=(0, 100), yticks=[0, 30, 70, 100], xticks=tick_values)
    oscillator.xaxis.set_major_formatter(FuncFormatter(
        lambda minutes, pos: (cutoff + timedelta(minutes=float(minutes))).strftime("%H:%M")))
    price.yaxis.set_major_locator(MaxNLocator(nbins=5))
    for axis in (price, oscillator):
        axis.grid(axis="y", color=GRID, linewidth=0.7, zorder=0)
        axis.tick_params(axis="both", labelsize=9, colors=MUTED, length=0, pad=6)
        axis.spines[:].set_visible(False)
    price.tick_params(axis="x", labelbottom=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blind", action="store_true", help="Display only the history available at the scan.")
    for option in ("bars", "report", "output"):
        parser.add_argument(f"--{option}", type=Path, required=True)
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    if not args.blind and hashlib.sha256(args.bars.read_bytes()).hexdigest() != report["input_sha256"]["market_bars.csv"]:
        parser.error("The supplied candles differ from the trial's recorded input.")
    scans = sorted(report["scans"], key=lambda scan: local_time(scan["as_of"]))
    scan = next((s for s in scans if s["ranked"]), None)
    if scan is None:
        parser.error("This trial has no ranked observations to plot.")
    chosen = scan["ranked"][0]
    cutoff, as_of = local_time(scan["bar_end"]), local_time(scan["as_of"])
    end = cutoff
    if not args.blind:
        outcome = next((item for item in report.get("outcomes", []) if item["as_of"] == scan["as_of"]), None)
        if outcome is None:
            parser.error("Use --blind with the blind ledger or provide the scored report to display the outcome.")
        delay, end = local_time(outcome["window_start"]), local_time(outcome["window_end"])
    bars = session_bars(args.bars, chosen["symbol"], cutoff, end, as_of)
    past = [r for r in bars if r["x"] <= 0][-35:]
    if len(past) < 20 or past[-1]["x"] != 0:
        parser.error("The first ranked observation needs a complete warm-up through the cutoff.")
    if past[-1]["source"] != chosen["source"] or not all(math.isclose(past[-1][key], chosen[field])
            for key, field in (("close", "close"), ("lower", "lower_band"), ("upper", "upper_band"), ("rsi", "rsi"))):
        parser.error("The supplied scan history differs from the selected observation in the ledger.")
    levels = {"support": chosen["previous_low"], "resistance": chosen["previous_high"]}
    widths = [1] if args.blind else [2.2, 1]
    fig, axes = plt.subplots(2, len(widths), figsize=(13, 7.2), sharex="col", squeeze=False,
                             gridspec_kw={"height_ratios": [3.0, 1], "width_ratios": widths})
    fig.subplots_adjust(left=0.09, right=0.96, top=0.73, bottom=0.21, hspace=0.17, wspace=0.14)
    left_ticks = [r["x"] for r in past if (cutoff + timedelta(minutes=r["x"])).minute % 30 == 0]
    draw_panel(axes[0, 0], axes[1, 0], past, left_ticks, cutoff, levels, chosen["direction"])
    scan_minute = (as_of - cutoff).total_seconds() / 60
    for axis in axes[:, 0]:
        axis.set_xlim(past[0]["x"] - 6, scan_minute + 2)
        axis.axvline(scan_minute, color=INK, linewidth=1, linestyle=":")
    axes[0, 0].set_ylabel("Price (INR)", color=MUTED)
    axes[1, 0].set_ylabel("Cutler RSI (14)", color=MUTED)
    axes[0, 0].set_title(f"At the {as_of:%H:%M} scan", color=INK, loc="left", fontsize=13, pad=12)
    if args.blind:
        review_start = cutoff + FIVE_MINUTES
        review_end = review_start + timedelta(minutes=30)
        note = (f"Blind review. Would you watch for a return to {chosen['direction']} "
                f"between {review_start:%H:%M} and {review_end:%H:%M}?")
    else:
        first_minute = (delay - cutoff).total_seconds() / 60
        final_minute = (end - cutoff).total_seconds() / 60
        future = [r for r in bars if r["x"] > 0]
        if [r["x"] for r in future] != list(range(5, int(final_minute) + 1, 5)):
            parser.error("The first ranked observation needs a complete reveal window.")
        reveal_ticks = [0, *range(int(first_minute), int(final_minute) + 1, 10)]
        draw_panel(axes[0, 1], axes[1, 1], future, reveal_ticks, cutoff, levels, chosen["direction"])
        for axis in axes[:, 1]:
            axis.set_xlim(-1, final_minute + 1)
            axis.axvspan(first_minute, final_minute, color="#f2e3ca", alpha=0.35, zorder=-1)
            axis.axvline(first_minute, color="#946222", linewidth=1, linestyle=":")
        visited = outcome["indicators"]["level_visited"]
        observation = {True: "Level reached", False: "Level untouched", None: "Outcome unknown"}[visited]
        axes[0, 1].set_title(f"After the scan  ·  {observation}", color=INK, loc="left", fontsize=13, pad=12)
        note = (f"First top-ranked observation in this replay. The shaded window runs from {delay:%H:%M} "
                f"to {end:%H:%M}, after one five-minute bar of delay.")
    fig.text(0.09, 0.92, f"{chosen['symbol']} approached prior-session {chosen['direction']}",
             size=23, weight="bold", color=INK)
    fig.text(0.09, 0.865, f"{cutoff:%d %B %Y}   ·   Five-minute stock candles   ·   All times IST",
             size=12, color=MUTED)
    handles = [Line2D([0], [0], color=SUPPORT, linestyle="--", label=f"Prior low  {levels['support']:,.2f}"),
               Line2D([0], [0], color=RESISTANCE, linestyle="--", label=f"Prior high  {levels['resistance']:,.2f}"),
               Line2D([0], [0], color=BAND, label="Bollinger Bands (20, 2)")]
    fig.legend(handles=handles, loc="center left", bbox_to_anchor=(0.085, 0.815),
               ncols=3, fontsize=10, frameon=False, labelcolor=INK)
    fig.text(0.09, 0.11, note, size=10, color=INK)
    fig.text(0.09, 0.065, f"Historical reconstruction  ·  Source: {past[-1]['source']}", size=9, color=MUTED)
    fig.savefig(args.output, dpi=165, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
