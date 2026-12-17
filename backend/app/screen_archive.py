"""Replay the cash screens on four fixed historical samples, outside the live paper ledger."""

from collections import Counter
from datetime import datetime, time
from functools import lru_cache
import hashlib
import json

from . import chart_trial as archive, methods_holdout, shortlist_holdout, strategy_tests
from .chart_context import CLOSE, OPEN
from .loader import IST, parse_timestamp
from .paper_outcomes import HOLD, entry_at
from .relative_moves import close_return_pct
from .shortlist_holdout import ROOT, digest, save_once
from .shortlist_test import blind_digest
from .strategy_screens import period_at, rank_screens

VERSION = "retrospective-screen-archive-v1"
PERIODS = dict(sorted((shortlist_holdout.PERIODS | methods_holdout.PERIODS).items(), key=lambda p: p[1]))
STOPS = tuple(time(m // 60, m % 60) for m in range(9 * 60 + 20, 15 * 60 + 30, 5))
SKIPPED = ("sector_follow", "sector_fade")


def verified_hashes(directory, period):
    """Require the identical eligibility, ex-date, session and price inputs used by the earlier studies."""
    older = methods_holdout if period in methods_holdout.PERIODS else shortlist_holdout
    saved = json.loads((directory / older.BLIND_FILE).read_bytes())
    hashes = methods_holdout.inputs_key(directory)
    if (saved.get("inputs", saved.get("input_sha256")) != hashes
            or saved["blind_sha256"] != blind_digest(saved["scans"])):
        raise ValueError(f"{period} archive differs from the earlier frozen study.")
    membership = json.loads((directory / "membership_provenance.json").read_bytes())
    hashes["membership_actions.json"] = digest(directory / "membership_actions.json")
    for name, value in hashes.items():
        if name.startswith("membership") and name != "membership_provenance.json":
            if membership["output_sha256"][name] != value:
                raise ValueError(f"{period} membership provenance mismatch for {name}.")
    return hashes


def _row(b):
    return b.bar_start.isoformat(), b.bar_end.isoformat(), b.open, b.high, b.low, b.close, b.volume


def freeze_picks(scans, index, sessions):
    """Only the dated, eligible, action-screened candle prefixes reach the shared ranking code."""
    previous = {day: sessions[i - 1][0] for i, (day, _) in enumerate(sessions) if i}
    seen, picks = set(), []
    cache = {}
    for scan in scans:
        end, observed = parse_timestamp(scan["bar_end"]), parse_timestamp(scan["as_of"])
        session, period = end.date(), period_at(end)
        prior = previous[session]
        stocks = {}
        for symbol, state in scan["coverage"].items():
            if state not in ("qualified", "outside_rule"):
                continue
            old = archive.interval_bars(index, symbol, datetime.combine(prior, OPEN, IST),
                                        datetime.combine(prior, CLOSE, IST), observed)
            today = archive.interval_bars(index, symbol, datetime.combine(session, OPEN, IST), end, observed)
            if not old or not today:
                raise ValueError("A verified archive screen lacks a complete price prefix.")
            # Cache tuple formatting only. Each cutoff independently checks candle availability.
            for b in (*old, *today):
                if b not in cache:
                    cache[b] = _row(b)
            stocks[symbol] = dict(rows=[cache[b] for b in today], prior=[cache[b] for b in old],
                                  sector=None, receipt=max(b.available_at for b in today).isoformat())
        for pick in rank_screens(stocks):
            key = session, period, pick["method"], pick["symbol"]
            if key in seen:
                continue
            seen.add(key)
            picks.append(dict(**pick, period=period, session=session.isoformat(), bar_end=scan["bar_end"],
                              scan_as_of=scan["as_of"], price_available_at=stocks[pick["symbol"]]["receipt"]))
    return picks


def prepare(directory, period):
    hashes = verified_hashes(directory, period)
    inputs = archive.read_inputs(directory)
    # Reuse rank_scan's coverage pass, including the pre-period exchange price check.
    blind, index = archive.build_blind_trial(
        directory, period, inputs=inputs, scan_times=STOPS, cohort_spec=(archive.NOVEMBER_STOCKS, *PERIODS[period]),
        unusable_sessions=shortlist_holdout.unusable_sessions(directory))
    scans = blind.pop("scans")
    picks = freeze_picks(scans, index, inputs[2])
    if hashes != verified_hashes(directory, period):
        raise ValueError("Archive changed while ranking.")
    header = {k: blind[k] for k in ("evaluation_start", "evaluation_end", "symbols", "sources", "availability",
                                    "archive_revision", "price_basis_check", "excluded_sessions")}
    return dict(**header, period=period, input_sha256=hashes, scan_count=len(scans),
                sessions=len({s["bar_end"][:10] for s in scans}),
                coverage=dict(Counter(v for s in scans for v in s["coverage"].values())),
                signals=picks, signals_sha256=blind_digest(picks)), index


def score(pick, index):
    """Score only the six complete bars following the same manual review delay as the live study."""
    start = entry_at(pick["scan_as_of"])
    end = start + HOLD
    row = dict(session=pick["session"], period=pick["period"], method=pick["method"], symbol=pick["symbol"],
               entry_at=start.isoformat(), exit_at=end.isoformat(), gross=None)
    if end.date().isoformat() != pick["session"] or end.time() > CLOSE:
        return dict(row, status="ineligible")
    bars = archive.interval_bars(index, pick["symbol"], start, end, end + archive.LAG)
    if not bars or not bars[0].volume or not bars[-1].volume:
        return dict(row, status="missing")
    change = close_return_pct(bars[0].open, bars[-1].close)
    return dict(row, status="scored", available_at=max(b.available_at for b in bars).isoformat(),
                entry_price=bars[0].open, exit_price=bars[-1].close,
                gross=float(change if pick["direction"] == "long" else -change))


def summarize(rows):
    result = strategy_tests.summarize(rows)
    for period in result:
        period["methods"] = [m for m in period["methods"] if m["method"] not in SKIPPED]
    return result


def metadata_for_run():
    return dict(version=VERSION, screening_version=strategy_tests.VERSION,
                protocol_sha256=blind_digest(strategy_tests.PROTOCOL),
                methods={k: list(v) for k, v in strategy_tests.METHODS.items() if k not in SKIPPED},
                assumptions=[
                    "Exploratory historical cash-stock replay. These periods were studied previously.",
                    "Fixed 12-name sample before dated exclusions. No dated sector roster, no sector methods.",
                    "Modeled receipts one minute after close and prior derivatives files at next regular open.",
                    "Completed bars every five minutes from 09:20 to 15:25 IST. First top-five appearance per stock, method, session and time period.",
                    "Next bar open at least 60 seconds after publication. Six bars held. 5 and 10 bp cost scenarios.",
                    "Repeated and overlapping observations. No option prices, executable fills or portfolio returns."])


def summary_for_desk():
    """Verify immutable replay files once per local revision. Never trigger an archive run."""
    target = ROOT / "artifacts" / "desk" / VERSION
    if not (target / "report.json").is_file():
        return None
    stats = [(target / name).stat() for name in ("report.json", "signals.json", "outcomes.json")]
    identity = tuple((s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns) for s in stats)
    return _verified_summary(target, identity, blind_digest(metadata_for_run()))


@lru_cache(maxsize=1)
def _verified_summary(target, identity, protocol):
    report = json.loads((target / "report.json").read_bytes())
    raw, results = (target / "signals.json").read_bytes(), (target / "outcomes.json").read_bytes()
    if (hashlib.sha256(raw).hexdigest() != report["ledger_sha256"]
            or hashlib.sha256(results).hexdigest() != report["outcomes_sha256"]):
        raise ValueError("The retrospective ledger or its outcomes differ from the report.")
    ledger, outcomes = json.loads(raw), json.loads(results)
    for record in (report, ledger):
        if blind_digest({k: record[k] for k in metadata_for_run()}) != protocol:
            raise ValueError("The retrospective screen protocol has changed.")
    if any(set(group) != set(PERIODS) for group in (ledger["archives"], outcomes, report["cohorts"])):
        raise ValueError("Unexpected retrospective archives.")
    all_rows, level_picks = [], []
    for period, rows in outcomes.items():
        study = ledger["archives"][period]
        start, end = PERIODS[period]
        picks = study.pop("signals")
        if (study["period"] != period or study["evaluation_start"] != start.isoformat()
                or study["evaluation_end"] != end.isoformat() or study["symbols"] != list(archive.NOVEMBER_STOCKS)
                or study["scan_count"] != len(STOPS) * study["sessions"]
                or study["signals_sha256"] != blind_digest(picks)
                or report["cohorts"][period] != dict(**study, summary=summarize(rows))):
            raise ValueError("Inconsistent retrospective cohort.")
        days = set()
        for pick, row in zip(picks, rows, strict=True):
            cutoff = parse_timestamp(pick["bar_end"])
            if (not start <= cutoff.date() <= end or row["session"] != cutoff.date().isoformat()
                    or row["period"] != period_at(cutoff) or row["method"] not in report["methods"]
                    or row["symbol"] not in study["symbols"] or row["status"] not in {"scored", "missing", "ineligible"}
                    or any(row[k] != pick[k] for k in ("session", "method", "period", "symbol"))):
                raise ValueError("Inconsistent retrospective signal or outcome.")
            days.add(row["session"])
            if row["method"] == "levels" and row["status"] == "scored":
                level_picks.append((pick, row["gross"]))
        if len(days) != study["sessions"]:
            raise ValueError("Inconsistent archive session count.")
        all_rows.extend(rows)
    if report["combined"] != summarize(all_rows):
        raise ValueError("Inconsistent combined strategy results.")
    return {"version": VERSION, "from": min(r["session"] for r in all_rows),
            "to": max(r["session"] for r in all_rows), "sessions": len({r["session"] for r in all_rows}),
            "max_stocks": len(archive.NOVEMBER_STOCKS),
            "periods": strategy_tests.with_filters(report["combined"], level_picks)}


def main():
    target = ROOT / "artifacts" / "desk" / VERSION
    target.mkdir(mode=0o700, parents=True, exist_ok=True)
    metadata = metadata_for_run()
    frozen, indices = {}, {}
    for period in PERIODS:
        frozen[period], indices[period] = prepare(ROOT / "private-data" / f"shortlist-{period}", period)
    ledger = target / "signals.json"
    save_once(ledger, {**metadata, "archives": frozen})
    # No forward price window is requested until every period's selections are on disk.
    saved = json.loads(ledger.read_bytes())["archives"]
    outcomes, cohorts = {}, {}
    for period, study in saved.items():
        picks = study.pop("signals")
        if study["signals_sha256"] != blind_digest(picks):
            raise ValueError("The saved screen ledger failed its integrity check.")
        outcomes[period] = [score(p, indices[period]) for p in picks]
        cohorts[period] = dict(**study, summary=summarize(outcomes[period]))
    save_once(target / "outcomes.json", outcomes)
    report = dict(**metadata, ledger_sha256=digest(ledger), outcomes_sha256=digest(target / "outcomes.json"),
                  cohorts=cohorts, combined=summarize([r for rows in outcomes.values() for r in rows]))
    save_once(target / "report.json", report)
    print(f"Historical replay only · {target / 'report.json'}")


if __name__ == "__main__":
    main()
