"""Freeze both stock-chart method trials, then score the same saved observations."""

import argparse
import json
from datetime import date
from pathlib import Path

from .chart_trial import NOVEMBER_STOCKS, build_blind_trial, read_inputs
from .shortlist_holdout import ROOT, INPUTS, digest, save_once, unusable_sessions
from .shortlist_test import PRIMARY_STOPS, blind_digest
from .strategy_trial import FIVE_MINUTE_STOPS

PERIODS = {"january": (date(2026, 1, 5), date(2026, 1, 23)), "march": (date(2026, 3, 2), date(2026, 3, 27))}
PROTOCOL = ROOT / "docs" / "METHODS_TRIAL.md"
VERSION = "cash-methods-comparison-v1"
BLIND_FILE = "methods-blind.json"
REPORT_FILE = "methods-report.json"


def inputs_key(directory):
    return {name: digest(directory / name) for name in INPUTS}


def prepare(directory, period):
    from .methods_trial import freeze_methods

    start, end = PERIODS[period]
    hashes = inputs_key(directory)
    inputs = read_inputs(directory)
    base, index = build_blind_trial(directory, period, inputs=inputs, scan_times=FIVE_MINUTE_STOPS,
                                    cohort_spec=(NOVEMBER_STOCKS, start, end),
                                    unusable_sessions=unusable_sessions(directory))
    scans = freeze_methods(base, index, inputs[2])
    expected_dates = {day.isoformat() for day, kind in inputs[2] if start <= day <= end
                      and kind == "regular" and day.isoformat() not in base["excluded_sessions"]}
    expected = {(day, t.isoformat(timespec="minutes")) for day in expected_dates for t in PRIMARY_STOPS}
    actual = {(row["bar_end"][:10], row["bar_end"][11:16]) for row in scans}
    if expected != actual or len(scans) != len(expected) or not scans:
        raise ValueError("Study does not contain all nine fixed cutoffs for each verified regular session.")
    if inputs_key(directory) != hashes:
        raise ValueError("Inputs changed during preparation.")
    metadata = {k: base[k] for k in ("mode", "evaluation_start", "evaluation_end", "availability", "sources",
                                      "symbols", "price_basis_check", "archive_revision", "excluded_sessions")}
    return {**metadata, "period": period, "version": VERSION, "protocol_sha256": digest(PROTOCOL),
            "input_sha256": hashes, "blind_sha256": blind_digest(scans), "scans": scans}, index


def run(stage, root):
    from .methods_trial import score_methods

    # Finish checking both frozen ledgers before any call can read a forward price window.
    ready = []
    for period in PERIODS:
        directory = root / f"shortlist-{period}"
        ledger, index = prepare(directory, period)
        path = directory / BLIND_FILE
        if stage == "freeze":
            save_once(path, ledger)
        else:
            saved = json.loads(path.read_bytes())
            if saved != json.loads(json.dumps(ledger, allow_nan=False)):
                raise ValueError(f"Saved {period} blind observations differ from the current rule or inputs.")
            ready.append((directory, saved, index))
        print(f"{period} · {len(ledger['scans'])} blind scans · {ledger['blind_sha256']}")
    for directory, ledger, index in ready:
        scans = ledger.pop("scans")
        scored = score_methods(scans, index)
        if inputs_key(directory) != ledger["input_sha256"] or blind_digest(scans) != ledger["blind_sha256"]:
            raise ValueError("Frozen records or archive changed while scoring.")
        save_once(directory / REPORT_FILE, {**ledger, **scored})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze", "score"))
    parser.add_argument("--root", type=Path, default=ROOT / "private-data")
    args = parser.parse_args()
    try:
        run(args.stage, args.root)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
