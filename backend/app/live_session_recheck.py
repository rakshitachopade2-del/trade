"""Publish a corrected cash-session interpretation of an already running legacy Kite collector."""

import argparse
from contextlib import closing
from datetime import date, datetime, time, timedelta
import json
from pathlib import Path
import sqlite3
import time as clock_time

from . import live_scanner as live
from .cas_evidence import prior_cas_evidence
from .kite_capture_data import DATABASE, ELIGIBILITY_SOURCE, INTERVAL, SOURCE, completed_rows, continuous_close
from .kite_check import CheckError
from .loader import IST, parse_timestamp
from .session_cutoff import collection_deadline, run_collection_cli

LEGACY = "cash-level-review-live-v1"


def next_source(db, day, now):
    """Only fully attempted legacy rounds qualify. A prior recheck can never become input."""
    opening = datetime.combine(day, time(9, 15), IST)
    close = continuous_close(day, cas_eligible=True, regular=day.weekday() < 5)
    if close is None:
        return None
    end = datetime.combine(day, close, IST)
    row = db.execute("""SELECT as_of, bar_end, payload, prices, receipts FROM workspace_scans
        WHERE bar_end BETWEEN ? AND ? AND as_of<=? AND json_extract(payload,'$.rule_version')=?
        AND json_extract(payload,'$.replay_origin') IS NULL
        AND NOT EXISTS(SELECT 1 FROM json_each(workspace_scans.payload,'$.coverage') WHERE value='cycle_deadline')
        ORDER BY bar_end DESC, as_of DESC LIMIT 1""",
        (live.timestamp(opening + INTERVAL), live.timestamp(end), live.timestamp(now), LEGACY)).fetchone()
    if row is None:
        return None
    existing = db.execute("""SELECT 1 FROM workspace_scans WHERE bar_end>=?
        AND json_extract(payload,'$.rule_version')=? AND (json_extract(payload,'$.replay_origin') IS NULL
        OR json_extract(payload,'$.replay_origin.source_as_of')=?) LIMIT 1""",
        (row["bar_end"], live.RULE, row["as_of"])).fetchone()
    return None if existing else row


def verified_rows(db, symbol, token, day, end, receipt):
    """Return the last known version of every continuous-session bar, including the last interval."""
    opening = datetime.combine(day, time(9, 15), IST)
    versions = db.execute("""SELECT bar_start,bar_end,open,high,low,close,volume,available_at,source
        FROM scan_candle_versions WHERE symbol=? AND token=? AND bar_start>=? AND bar_start<?
        AND available_at<=? ORDER BY bar_start,available_at""",
        (symbol, token, opening.isoformat(), end.isoformat(timespec="seconds"), live.timestamp(receipt)))
    latest = {row["bar_start"]: row for row in versions}
    if len(latest) != (end - opening) // INTERVAL or not latest:
        return [], None
    raw, latest_receipt = [], None
    for i, (start, row) in enumerate(latest.items()):
        ended = opening + (i + 1) * INTERVAL
        seen = parse_timestamp(row["available_at"])
        if (parse_timestamp(start) != ended - INTERVAL or parse_timestamp(row["bar_end"]) != ended
                or not ended <= seen <= receipt or row["source"] != SOURCE.format(instrument_token=token)):
            return [], None
        raw.append([start, row["open"], row["high"], row["low"], row["close"], row["volume"]])
        latest_receipt = max(seen, latest_receipt) if latest_receipt else seen
    try:
        return completed_rows(raw, day, end), latest_receipt
    except CheckError:
        return [], None


def reconstruct_inputs(db, raw, scan, prior, evidence):
    """Recompute stock setups using each original receipt as its candle-version cutoff."""
    cutoff, original = parse_timestamp(raw["bar_end"]), parse_timestamp(raw["as_of"])
    day = cutoff.date()
    if raw["bar_end"] != scan["bar_end"] or raw["as_of"] != scan["as_of"] or scan["session_date"] != day.isoformat():
        raise ValueError("The scan identity differs from the stored observation.")
    membership_seen = parse_timestamp(scan["universe_observed_at"])
    master = db.execute("SELECT members_json FROM universe_snapshots WHERE observed_at=? AND session_date=? AND source=?",
                        (scan["universe_observed_at"], day.isoformat(), ELIGIBILITY_SOURCE)).fetchone()
    if not master or membership_seen > original:
        return None
    tokens = json.loads(master[0])
    states = dict(scan["coverage"])
    if set(tokens) != set(states):
        raise ValueError("The original scan's membership and coverage differ.")
    current_prices, original_receipts = json.loads(raw["prices"]), json.loads(raw["receipts"])
    batches, levels, prices, receipts, ranked = {}, {}, {}, {}, []
    exdates = set(scan["corporate_actions"]["symbols"])
    for symbol, token in tokens.items():
        if symbol not in original_receipts or symbol not in current_prices:
            if states[symbol] in {"qualified", "outside_rule", "warming_up"}:
                states[symbol] = "missing_current_bars"
            continue
        receipt = parse_timestamp(original_receipts[symbol])
        if not cutoff <= receipt <= original:
            raise ValueError("The original scan contains a receipt outside its observation window.")
        current, _ = verified_rows(db, symbol, token, day, cutoff, receipt)
        if not current or current[-1][5] != current_prices[symbol]:
            states[symbol] = "missing_current_bars"
            continue
        prices[symbol], receipts[symbol] = current[-1][5], original_receipts[symbol]
        batches[symbol] = token, current
        if symbol in exdates:
            states[symbol] = "known_ex_date"
            continue
        cas_member = None
        if evidence and symbol in evidence["members"]:
            cas_member = True
        elif evidence and symbol in evidence.get("ineligible_members", ()):
            cas_member = False
        close = continuous_close(prior, cas_eligible=cas_member) if prior else None
        if close is None:
            states[symbol] = "missing_previous_session"
            continue
        bars, seen = verified_rows(db, symbol, token, prior, datetime.combine(prior, close, IST), original)
        if not bars:
            states[symbol] = "missing_previous_session"
            continue
        basis_seen = max(seen, parse_timestamp(evidence["observed_at"])) if evidence else seen
        basis = prior, max(r[3] for r in bars), min(r[4] for r in bars), basis_seen
        levels[symbol] = basis
        state, setup, _ = live.assess_stock(symbol, token, current, basis, cutoff, receipt)
        states[symbol] = state
        if setup is not None:
            setup["available_at"] = live.timestamp(max(receipt, basis_seen))
            ranked.append(setup)
    return dict(membership_seen=membership_seen, coverage=states, candidates=ranked, prices=prices,
                receipts=receipts, input_batches=batches, prior_levels=levels)


def recheck(path, day, *, clock=lambda: datetime.now(IST), evidence_reader=prior_cas_evidence):
    """Compute from pinned original prices and publish with the real reassessment time."""
    now = clock()
    if now.date() != day or not path.is_file():
        return None
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=15)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='workspace_scans' AND type='table'").fetchone():
            return None
        raw = next_source(db, day, now)
        if raw is None:
            return None
        scan = json.loads(raw["payload"])
        cutoff, original = parse_timestamp(raw["bar_end"]), parse_timestamp(raw["as_of"])
        reference = scan.get("previous_session_evidence") or {}
        if not scan.get("previous_session") or reference.get("session_date") != scan["previous_session"]:
            return None
        prior = date.fromisoformat(scan["previous_session"])
        if (prior >= day or reference.get("completed_bars") != 75 or parse_timestamp(reference["available_at"]) > original
                or parse_timestamp(reference["first_start"]) != datetime.combine(prior, time(9, 15), IST)
                or parse_timestamp(reference["last_end"]) != datetime.combine(prior, time(15, 30), IST)):
            return None
        evidence = evidence_reader(prior, now)
        if (not evidence or evidence["trade_date"] != prior.isoformat()
                or parse_timestamp(evidence["observed_at"]) > now):
            return None
        inputs = reconstruct_inputs(db, raw, scan, prior, evidence)
        if not inputs:
            return None
        market = (scan.get("relative_moves") or {}).get("market")
        origin = {"source_as_of": raw["as_of"], "source_rule": scan["rule_version"],
                  "schedule_observed_at": evidence["observed_at"], "prior_membership_source": evidence["source_url"],
                  "prior_membership_sha256": evidence["source_sha256"], "prior_session": prior.isoformat()}
    published = clock()
    if published.date() != day:
        return None
    return live.save_scan(path, cutoff, published, prior, **inputs, actions=scan["corporate_actions"],
                          previous_evidence=reference, market_context=market, replay_origin=origin)


def run_session(session, close, watch):
    end = datetime.combine(session, close, IST)
    deadline = end + 2 * INTERVAL
    if watch:
        deadline = min(deadline, collection_deadline(end))
    while datetime.now(IST) < deadline:
        scan = recheck(Path(DATABASE), session)
        if scan:
            print(f"{scan['bar_end']} | published {scan['as_of']} | {scan['screened']} screened | "
                  f"{scan['qualified']} qualified", flush=True)
            if parse_timestamp(scan["bar_end"]).time() == close:
                break
        remaining = (deadline - datetime.now(IST)).total_seconds()
        if not watch or remaining <= 0:
            break
        clock_time.sleep(min(4, remaining))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=date.fromisoformat, required=True)
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    close = continuous_close(args.session, cas_eligible=True, regular=args.session.weekday() < 5)
    if close is None or args.session != datetime.now(IST).date():
        parser.error("Select the current regular session on the host Mac.")
    if args.watch:
        run_collection_cli(lambda: run_session(args.session, close, True))
    else:
        run_session(args.session, close, False)


if __name__ == "__main__":
    main()
