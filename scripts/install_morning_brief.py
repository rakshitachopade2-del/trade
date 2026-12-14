"""Inspect, cancel or explicitly schedule one local quarterly brief on this Mac."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app import brief_schedule, exchange_brief
from backend.app.loader import parse_timestamp
from backend.app.session_cutoff import run_collection_cli


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("status")
    actions.add_parser("uninstall")
    actions.add_parser("run-now")
    install = actions.add_parser("install", help="Schedule one run at an offset-aware timestamp.")
    install.add_argument("--at", required=True, help="Example 2026-12-15T06:00+05:30")
    install.add_argument("--include-news", action="store_true")
    args = parser.parse_args()
    if args.action == "run-now":
        return run_collection_cli(exchange_brief.collect_and_report)
    if args.action == "install":
        brief_schedule.configure(parse_timestamp(args.at), args.include_news)
    elif args.action == "uninstall":
        brief_schedule.configure()
    print(json.dumps(brief_schedule.schedule_status(exchange_brief.now_ist()), indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, brief_schedule.ScheduleError, subprocess.SubprocessError) as exc:
        raise SystemExit(str(exc)) from None
