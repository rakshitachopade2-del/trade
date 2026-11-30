"""Freeze and then evaluate the predeclared shortlist holdouts using local files."""

import argparse
import hashlib
import json
import os
import tempfile
from datetime import date
from pathlib import Path

from .chart_trial import INPUT_FILES, NOVEMBER_STOCKS, build_blind_trial, read_inputs
from .loader import DataValidationError, read_records, required
from .strategy_trial import FIVE_MINUTE_STOPS, RULE_VERSIONS

ROOT = Path(__file__).resolve().parents[2]
PROTOCOL = ROOT / "docs" / "SHORTLIST_TEST.md"
PERIODS = {"december": (date(2025, 12, 1), date(2025, 12, 24)),
           "february": (date(2026, 2, 9), date(2026, 2, 27))}
INPUTS = (*INPUT_FILES, "membership_provenance.json", "membership_unusable_sessions.csv")
BLIND_FILE = "shortlist-blind.json"
REPORT_FILE = "shortlist-report.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identity(directory, period):
    key = {"study": f"{period}-shortlist-v1", "rules": RULE_VERSIONS, "protocol_sha256": digest(PROTOCOL),
           "inputs": {name: digest(directory / name) for name in INPUTS}}
    if period == "february":
        key["replication_protocol_sha256"] = digest(PROTOCOL.with_name("SHORTLIST_REPLICATION.md"))
    return key


def unusable_sessions(directory):
    def parse(row):
        symbol = required(row, "symbol")
        day = date.fromisoformat(required(row, "date"))
        known = date.fromisoformat(required(row, "known_on"))
        if symbol not in NOVEMBER_STOCKS or known >= day:
            raise ValueError("Expected a cohort stock and an exceptional session known in advance.")
        return symbol, day, known, required(row, "reason"), required(row, "source")

    errors = []
    entries = read_records(directory, "membership_unusable_sessions.csv",
                           ["symbol", "date", "known_on", "reason", "source"], parse,
                           lambda item: item[:2], errors)
    if errors:
        raise DataValidationError(errors)
    return {entry[:2] for entry in entries}


def save_once(path, record):
    """Atomically publish a finished record, accepting identical concurrent replays."""
    payload = json.dumps(record, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    with tempfile.NamedTemporaryFile(dir=path.parent) as temp:
        temp.write(payload)
        temp.flush()
        os.fsync(temp.fileno())
        try:
            os.link(temp.name, path)
        except FileExistsError:
            if path.read_bytes() != payload:
                raise ValueError(f"Existing {path.name} differs. Preserve it and version the study.")


def run(directory, period, score=False):
    from .shortlist_test import blind_digest, freeze_shortlist, score_frozen_shortlist

    key = identity(directory, period)
    inputs = read_inputs(directory)
    sessions = inputs[2]
    blind, index = build_blind_trial(directory, key["study"], cohort_spec=(NOVEMBER_STOCKS, *PERIODS[period]), inputs=inputs,
                                     scan_times=FIVE_MINUTE_STOPS, unusable_sessions=unusable_sessions(directory))
    frozen = freeze_shortlist(blind, index, sessions)
    snapshot = {k: blind[k] for k in ("mode", "evaluation_start", "evaluation_end", "symbols", "availability",
                                      "archive_revision", "sources", "price_basis_check", "excluded_sessions")}
    metadata = {**snapshot, **key, "blind_sha256": blind_digest(frozen)}
    if key != identity(directory, period):
        raise ValueError("Archive inputs changed during the freeze.")
    ledger = {**metadata, "scans": frozen}
    if not score:
        save_once(directory / BLIND_FILE, ledger)
        return metadata
    saved = json.loads((directory / BLIND_FILE).read_bytes())
    if saved != json.loads(json.dumps(ledger)):
        raise ValueError("The saved blind ledger does not match these inputs and rules.")
    results = score_frozen_shortlist(saved["scans"], index)
    if results["blind_sha256"] != metadata["blind_sha256"] or key != identity(directory, period):
        raise ValueError("Blind ledger or inputs changed during scoring.")
    save_once(directory / REPORT_FILE, {**metadata, **results})
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze", "score"))
    parser.add_argument("--period", choices=PERIODS, default="december")
    parser.add_argument("--directory", type=Path)
    args = parser.parse_args()
    try:
        directory = args.directory or ROOT / "private-data" / f"shortlist-{args.period}"
        metadata = run(directory, args.period, score=args.stage == "score")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"{args.stage} complete for {metadata['study']} · blind SHA-256 {metadata['blind_sha256']}")


if __name__ == "__main__":
    main()
