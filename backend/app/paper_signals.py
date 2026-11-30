"""Freeze first displayed, actionable stock observations using only the original inputs."""

import json
import math
import sqlite3
from contextlib import closing
from datetime import datetime, time, timedelta
from pathlib import Path

from .chart_patterns import chart_setup
from .kite_capture_data import CASH_FEED, ELIGIBILITY_SOURCE, INTERVAL, SOURCE, continuous_close
from .live_relative import INDEX_NAME, reference_window
from .live_scanner import RULE as CHART_RULE, timestamp
from .live_session_recheck import verified_rows
from .loader import IST, parse_timestamp
from .move_catalyst import RULE_VERSION as NEWS_RULE
from .relative_moves import RETURN_BARS, RULE_VERSION as RELATIVE_RULE, THRESHOLD_PP, close_return_pct
from .workspace_catalysts import review_scan


SIGNAL_RULE = "first-displayed-stock-session-v1"


def outlier_direction(candidate, bars, market, end, observed):
    window = reference_window(bars, end)
    if not window or market.get("status") != "observed" or market.get("name") != INDEX_NAME:
        return None
    if (parse_timestamp(market["period_start"]) != end - RETURN_BARS * INTERVAL
            or parse_timestamp(market["bar_end"]) != end
            or not end <= parse_timestamp(market["available_at"]) <= observed):
        return None
    stock_return = close_return_pct(window[0][5], window[-1][5])
    index_return = close_return_pct(market["first_close"], market["last_close"])
    excess = stock_return - index_return
    if (abs(excess) < THRESHOLD_PP
            or not math.isclose(candidate["stock_return_pct"], float(stock_return), abs_tol=1e-9)
            or not math.isclose(candidate["benchmark_return_pct"], float(index_return), abs_tol=1e-9)
            or not math.isclose(candidate["excess_pp"], float(excess), abs_tol=1e-9)):
        return None
    return "long" if excess > 0 else "short"


def level_direction(candidate, bars, end, published, token):
    if (candidate["instrument_token"] != token or candidate["source"] != SOURCE.format(instrument_token=token)
            or parse_timestamp(candidate["bar_end"]) != end
            or not end <= parse_timestamp(candidate["available_at"]) <= published
            or parse_timestamp(candidate["previous_levels_observed_at"]) > published
            or candidate["close"] != bars[-1][5]):
        return None
    setup = chart_setup(candidate["previous_high"], candidate["previous_low"], [r[5] for r in bars])
    if not setup or (setup["direction"], setup["level"]) != (candidate["direction"], candidate["level"]):
        return None
    return "long" if setup["direction"] == "support" else "short"


def first_observations(db, scan, receipts, tokens, session, close, seen, news_path):
    end, published = parse_timestamp(scan["bar_end"]), parse_timestamp(scan["as_of"])
    origin = scan.get("replay_origin") or {}
    observed = parse_timestamp(origin.get("source_as_of", scan["as_of"]))
    member_time = parse_timestamp(scan["universe_observed_at"])
    actions = scan["corporate_actions"]
    if (not end <= observed <= published < end + INTERVAL or end > close or member_time > observed
            or scan["source"] != CASH_FEED or scan["state"] not in {"current", "partial"}
            or scan["session_date"] != session.isoformat() or end.date() != session
            or actions["status"] != "checked" or parse_timestamp(actions["observed_at"]) > observed
            or (origin and parse_timestamp(origin["schedule_observed_at"]) > published)):
        return []
    relative = scan.get("relative_moves") or {}
    outliers = relative.get("market_outliers", []) if relative.get("rule_version") == RELATIVE_RULE else []
    pending = []
    for family, candidates in (("outlier", outliers), ("level", scan["ranked"])):
        for rank, item in enumerate(candidates[:5], 1):
            symbol = item["symbol"]
            key = family, symbol
            coverage = scan["coverage"].get(symbol)
            if (key in seen or symbol not in tokens or symbol in actions["symbols"] or symbol not in receipts
                    or coverage not in {"warming_up", "outside_rule", "qualified"}):
                continue
            price_at = parse_timestamp(receipts[symbol])
            if not end <= price_at <= observed:
                continue
            token = tokens[symbol]
            bars, _ = verified_rows(db, symbol, token, session, end, price_at)
            if not bars:
                continue
            if family == "outlier":
                direction = outlier_direction(item, bars, relative["market"], end, observed)
            else:
                if coverage != "qualified" or item["rank"] != rank:
                    continue
                direction = level_direction(item, bars, end, published, token)
            if direction is None:
                continue
            seen.add(key)
            pending.append((family, rank, token, direction, item))

    if not pending:
        return []
    # Recompute precisely the annotation obtainable from the original price receipt.
    # The separate later_review and price outcome ledgers never participate in selection.
    annotated = review_scan(scan, path=news_path, require_cache=True)
    relative_news = annotated.get("relative_moves") or {}
    contexts = {r["symbol"]: r["catalyst"] for r in [*annotated["ranked"], *relative_news.get("market_outliers", [])]}
    records = []
    for family, rank, token, direction, item in pending:
        symbol = item["symbol"]
        news = contexts[symbol]
        if news["rule_version"] != NEWS_RULE or parse_timestamp(news["observed_at"]) != observed or news["later_review"]:
            raise ValueError("Unexpected news assessment for the decision cutoff")
        record = {
            "session": session.isoformat(), "symbol": symbol, "instrument_token": token,
            "family": family, "signal_direction": direction, "rank": rank, "level": item.get("level"),
            "excess_pp": news["excess_pp"], "stock_return_pct": news["stock_return_pct"],
            "scan_as_of": scan["as_of"], "bar_end": scan["bar_end"], "continuous_close": close.isoformat(),
            "price_observed_at": receipts[symbol], "news_observed_at": news["observed_at"],
            "universe_observed_at": scan["universe_observed_at"], "universe_source": ELIGIBILITY_SOURCE,
            "price_source": SOURCE.format(instrument_token=token), "action_source": actions["source"],
            "actions_observed_at": actions["observed_at"], "signal_rule": SIGNAL_RULE, "chart_rule": CHART_RULE,
            "relative_rule": relative.get("rule_version"), "news_rule": NEWS_RULE,
            "news_kind": news["news_context"]["kind"], "news_coverage": news["coverage_status"],
            "news_sources": [{"source": s["source"], "status": s["status"], "checked_at": s["checked_at"]}
                              for s in news["coverage"]],
            "news_evidence_ids": [e["id"] for e in news["evidence"]],
        }
        if family == "outlier":
            market = relative["market"]
            record.update(benchmark_source=market["source"], benchmark_observed_at=market["available_at"])
        records.append(record)
    return records


def freeze_signals(cash_path, news_path, session, as_of, *, after=None, seen=None):
    """Return the first eligible appearance per (family, symbol) in this session as of the cutoff.

    All timestamps in the local scan store are normalized to Asia/Kolkata by the collector.
    The price DB is held in one read transaction. Each news query is pinned to its own
    original receipt and uses the version of each source then available. A worker can
    resume after a publication cursor with its previously recorded (family, symbol) pairs.
    """
    through = timestamp(as_of)
    closing_time = continuous_close(session, cas_eligible=True)
    cash_path, news_path = Path(cash_path), Path(news_path)
    if not closing_time or not cash_path.is_file():
        return []
    close = datetime.combine(session, closing_time, IST)
    session_start = datetime.combine(session, time.min, IST)
    signals = []
    identified = set(seen or ())
    if isinstance(after, str):
        after = parse_timestamp(after)
    cursor = timestamp(after) if after is not None else ""
    with closing(sqlite3.connect(cash_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='workspace_scans'").fetchone():
            return []
        scans = db.execute("""SELECT s.as_of,s.bar_end,s.payload,s.receipts,u.members_json FROM workspace_scans s
            JOIN universe_snapshots u ON u.observed_at=json_extract(s.payload,'$.universe_observed_at')
            WHERE s.as_of>=? AND s.as_of<? AND s.as_of>? AND s.as_of<=? AND u.session_date=? AND u.source=?
            AND json_extract(s.payload,'$.rule_version')=? ORDER BY s.as_of""",
            (timestamp(session_start), timestamp(session_start + timedelta(days=1)), cursor, through,
             session.isoformat(), ELIGIBILITY_SOURCE, CHART_RULE))
        for row in scans:
            scan = json.loads(row["payload"])
            if scan["as_of"] != row["as_of"] or scan["bar_end"] != row["bar_end"]:
                raise ValueError("Scan identity differs from its saved payload")
            signals.extend(first_observations(db, scan, json.loads(row["receipts"]), json.loads(row["members_json"]),
                                              session, close, identified, news_path))
    return signals
