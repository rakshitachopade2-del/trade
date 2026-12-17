"""Read-only company context for completed opening windows. No changes to price ranks."""

from collections import defaultdict
from datetime import date, timedelta
import re
import sqlite3
from urllib.parse import urlsplit

from . import catalyst_sources as feeds, move_catalyst as classifier
from .exchange_brief import database
from . import nse_earnings as nse
from .loader import parse_timestamp
from .relative_moves import THRESHOLD_PP
from .workspace_catalysts import timed_quarterly_notices

RULE = "opening-company-context-v1"
HISTORY = timedelta(hours=classifier.LOOKBACK_HOURS)
CACHE_ERRORS = (OSError, sqlite3.Error, ValueError, KeyError, TypeError, AttributeError, OverflowError)
NEGATED = re.compile(r"\b(?:not|never|no longer|yet to|didn['’]t|hasn['’]t)\s+(?:been\s+)?"
                     r"(?:approv|declar|releas|announc|fil|publish|report|secur|sign|receiv|award)\w*", re.I)


def _time(value):
    try:
        return parse_timestamp(value)
    except ValueError:
        return None


def source_coverage(rows, start, end, at):
    """Only explicit continuous coverage can establish a completed search."""
    latest = {}
    for row in rows:
        checked = _time(row.get("checked_at"))
        key = row.get("source")
        if checked and checked <= at and (key not in latest or checked > latest[key][0]):
            latest[key] = checked, row
    checks, usable, complete, current = [], 0, 0, set()
    for feed in feeds.FEEDS:
        checked, row = latest.get(feed.key, (None, {}))
        status = row.get("status", "unchecked")
        if checked and status in {"ok", "partial"}:
            begins = _time(row.get("covered_from"))
            oldest = _time(row.get("oldest_published_at"))
            newest = _time(row.get("latest_published_at"))
            built = _time(row.get("feed_built_at"))
            times = (("covered_from", begins), ("oldest_published_at", oldest),
                     ("latest_published_at", newest), ("feed_built_at", built))
            if (row.get("source_kind") != feed.kind or (oldest and newest and oldest > newest)
                    or any(row.get(key) and (not value or value > checked) for key, value in times)):
                status = "invalid check"
            elif at - checked > feeds.MAX_POLL_AGE:
                status = "stale"
            elif not ((begins and begins <= min(end, checked)) or
                      (oldest and newest and oldest <= min(end, checked) and max(oldest, start - HISTORY) <= newest)):
                status = "window unverified"
            else:
                usable += 1
                if checked < end:
                    status = "checked before window ended"
                elif status == "ok":
                    current.add(feed.kind)
                    if begins and begins <= start - HISTORY:
                        complete += 1
                        status = "complete"
                    else:
                        status = "rolling feed only"
        checks.append(dict(source=feed.key, source_label=feed.label, status=status,
                           checked_at=checked.isoformat() if checked else None))
    coverage = "complete" if complete == len(feeds.FEEDS) else "partial" if usable else "unavailable"
    return coverage, checks, current >= classifier.SOURCE_KINDS


def _verified_period(period, published):
    try:
        return date.fromisoformat(period) <= published.date()
    except (TypeError, ValueError):
        return False


def _source_url(item):
    url = item.get("url") or ""
    if "notice_status" in item:
        if item["source"] in nse.FEEDS and item["source_kind"] == "company_filing" and nse.official_url(url):
            return url
    else:
        parts = urlsplit(url)
        for feed in feeds.FEEDS:
            if (item["source"] == feed.key and item["source_kind"] == feed.kind and parts.scheme == "https"
                    and parts.netloc in feed.item_hosts and parts.path.strip("/")):
                return url
    return None


def _category(item):
    """Require filing evidence for the stronger quarterly label, even with a convincing headline."""
    timing, category = item["timing"], item["classification"]
    if timing == "after_move":
        return "late_conflict" if category == "conflict" and _source_url(item) else "after_move"
    if timing == "unknown":
        return "unknown_time"
    if not _source_url(item):
        return "unknown"
    if category == "conflict":
        return category
    if NEGATED.search(item["title"] + " " + (item.get("summary") or "")):
        return "unconfirmed"
    published = parse_timestamp(item["published_at"])
    if "notice_status" in item:
        if item["notice_status"] in ("scheduled", "rescheduled", "cancelled"):
            return "scheduled_results"
        if (item["notice_status"] == "published" and item["source"] in {"NSE financial results", "NSE integrated filings"}
                and _verified_period(item.get("notice_period"), published)):
            return "earnings_release"
        return "unknown"
    attachment = item.get("attachment")
    if attachment:
        seen = _time(attachment.get("observed_at"))
        if (item["source"] == "nse_integrated" and nse.attachment(item["url"])
                and attachment.get("quarterly_verified") is True
                and attachment.get("symbol") == item["symbol"] and attachment.get("reporting_period", "").lower() == "quarterly"
                and _verified_period(attachment.get("period_end"), published)
                and seen and published <= seen <= parse_timestamp(item["first_seen_at"])):
            return "earnings_release"
        return "unknown"
    return "reported_earnings" if category == "earnings_release" else category


# Prefer conflicts to positive claims and distinguish a report from a verified filing.
PRIORITY = ("conflict", "late_conflict", "earnings_release", "specific_event", "reported_earnings", "unconfirmed", "unknown",
            "unknown_time", "scheduled_results", "routine", "general", "price_recap", "after_move")


def _lead(symbol, start, end, at, items):
    assessment = classifier.assess_catalyst(symbol, start, end, at, None, items, [])
    candidates = []
    for item in assessment["evidence"]:
        published = _time(item["published_at"])
        if item["timing"] == "outside_lookback" or (published and published > end + timedelta(days=1)):
            continue
        if published and published > parse_timestamp(item["first_seen_at"]):
            raise ValueError("An item was received before publication.")
        category = _category(item)
        candidates.append((category, item))
    if not candidates:
        return None, None
    # assess_catalyst returns newest first, with deterministic ties.
    category, item = min(candidates, key=lambda pair: PRIORITY.index(pair[0]))
    lead = {key: item[key] for key in ("published_at", "first_seen_at", "timing")}
    lead.update(title=item.get("title") or "Company item", summary=item.get("summary") or "",
                source_label=item.get("source_label") or item.get("source") or "Unidentified source",
                url=_source_url(item), classification=category)
    return category, lead


NOTES = {
    **classifier.NEWS_NOTES,
    "earnings_release": ("specific", "Quarterly filing verified", "Potentially material",
                         "The filing reports a completed quarter. Earnings surprise and price impact remain unknown."),
    "reported_earnings": ("uncertain", "Earnings report to verify", "Unknown",
                          "A report mentions results. The desk could not verify a matching quarterly filing here."),
    "price_recap": ("recap", "Price recap only", "Unknown",
                    "The headline describes the move without identifying an independent event."),
    "after_move": ("after_move", "Published too late", "Unknown",
                   "This item became public at or after the end of the measured window."),
    "late_conflict": ("uncertain", "Later dispute to check", "Unknown",
                      "A later item disputes a claim. Check what it refers to. It appeared too late to explain this move."),
    "complete": ("no_match", "No timely match", "Unknown",
                 "No timely company item matched in the checked feeds. Other news may exist."),
    "partial": ("incomplete", "No match in partial search", "Unknown",
                "Some checks ended early or covered only part of the search. The cause remains open."),
    "unavailable": ("unavailable", "News check unavailable", "Unknown",
                    "No usable source check covered this window. The cause remains open."),
}


def note(row, end, at, items, checks):
    """Assess only the item versions visible by this checkpoint. Never infer a fair price change."""
    start = parse_timestamp(row["start"])
    coverage, sources, _ = source_coverage(checks, start, end, at)
    category, lead = _lead(row["symbol"], start, end, at, items)
    kind, label, impact, reason = NOTES[category or coverage]
    if lead and lead["timing"] == "during_move":
        reason += " It was published during the move and can only relate to the remaining part."
    if lead and parse_timestamp(lead["first_seen_at"]) >= end and lead["timing"] in classifier.TIMELY:
        reason += " The desk first saw this item at or after the end of the price window."
    gap = row["sector_excess_pp"]
    attention = None
    if gap is not None and abs(gap) >= float(THRESHOLD_PP) and row["sector_peer_count"] >= 3:
        if kind in ("routine", "recap", "no_match", "after_move") and coverage == "complete":
            attention = "Large sector gap · weak explanation"
        elif kind != "specific":
            attention = "Large sector gap · cause unresolved"
    return dict(as_of=at.isoformat(), kind=kind, label=label, impact=impact, reason=reason, attention=attention,
                coverage=coverage, checks=sources, lead=lead)


def _read(path, symbols, since, cutoff):
    try:
        items, checks = feeds.read_evidence(symbols, as_of=cutoff, since=since, path=path)
        notices = timed_quarterly_notices(path, symbols, since, cutoff, cutoff, include_status=True)
        return {s: items.get(s, []) + notices.get(s, []) for s in symbols}, checks
    except CACHE_ERRORS:
        return {}, []


def review_row(row, end, observed, review_at, cache):
    """Review an existing price row against separately retrieved versions at each cutoff."""
    symbol = row["symbol"]

    def assess(at):
        items, checks = cache[at]
        try:
            return note(row, end, at, items.get(symbol, []), checks)
        except CACHE_ERRORS:
            return note(row, end, at, [], [])

    original = assess(observed)
    later = assess(review_at) if review_at and review_at > observed else None
    if later and dict(later, as_of=original["as_of"]) == original:
        later = None
    return dict(symbol=symbol, rule_version=RULE, classifier_version=classifier.RULE_VERSION,
                move_start=row["start"], move_end=end.isoformat(), observed_at=observed.isoformat(),
                original=original, later=later)


def annotate(opening, *, review_at=None, path=None):
    """Batch by original cutoff, including the earlier frozen first-15 capture, then review separately."""
    if opening.get("preview"):
        return opening
    windows = dict(opening["windows"])
    requests = defaultdict(set)
    starts = []
    for window in windows.values():
        if window["status"] != "available":
            continue
        observed = parse_timestamp(window["evidence_at"])
        rows = window["sector_top"] + window["stock_top"]
        starts.extend(parse_timestamp(row["start"]) for row in rows)
        requests[observed].update(r["symbol"] for r in rows)
        if review_at and review_at > observed:
            requests[review_at].update(r["symbol"] for r in rows)
    if not starts:
        return opening
    since = min(starts) - HISTORY
    cache = {at: _read(path or database(), names, since, at) for at, names in requests.items()}

    for key, window in windows.items():
        if window["status"] != "available":
            continue
        observed, end = map(parse_timestamp, (window["evidence_at"], window["end"]))
        by_symbol = {}
        for row in window["sector_top"] + window["stock_top"]:
            symbol = row["symbol"]
            if symbol not in by_symbol:
                by_symbol[symbol] = review_row(row, end, observed, review_at, cache)
        windows[key] = {**window, **{name: [dict(r, news=by_symbol[r["symbol"]]) for r in window[name]]
                                    for name in ("sector_top", "stock_top")}}
    return dict(opening, windows=windows)
