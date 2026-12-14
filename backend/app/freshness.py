"""One freshness block for every live desk endpoint.

The rule functions are pure: callers pass stored facts and a clock. The adapters at the
bottom read the existing worker markers and make no exchange, broker or model requests.
"""

from datetime import date, datetime, time, timedelta

from .kite_capture_data import continuous_close
from .loader import IST, parse_timestamp

VERSION = "freshness-v1"
# NSE/CMTR/71775, "Trading holidays for the calendar year 2026", dated 12 December 2025.
# Weekend-only entries are omitted. Add each year's circular when NSE publishes it.
HOLIDAY_CALENDARS = {
    2026: {
        "source": "NSE/CMTR/71775 (12 December 2025)",
        "url": "https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf",
        "days": {date(2026, 1, 26), date(2026, 3, 3), date(2026, 3, 26), date(2026, 3, 31), date(2026, 4, 3),
                 date(2026, 4, 14), date(2026, 5, 1), date(2026, 5, 28), date(2026, 6, 26), date(2026, 9, 14),
                 date(2026, 10, 2), date(2026, 10, 20), date(2026, 11, 10), date(2026, 11, 24),
                 date(2026, 12, 25)},
    },
}
OPEN = time(9, 15)
FIRST_BAR = time(9, 20)
CADENCE = timedelta(minutes=5)
INTRADAY_STALE = timedelta(minutes=12)
MIN_COVERAGE = 0.8
# A stock with one of these statuses received no usable price in the scan.
UNPRICED = {"cycle_deadline", "price_request_failed", "missing_current_bars"}


def trading_day(day: date) -> bool | None:
    """True or False from the exchange calendar. None for a weekday in a year without a loaded list."""
    if day.weekday() >= 5:
        return False
    calendar = HOLIDAY_CALENDARS.get(day.year)
    return None if calendar is None else day not in calendar["days"]


def session_close(day: date) -> time:
    # The scanner's last bar: 15:15 for the closing-auction universe until 7 Dec 2026, then 15:30.
    return continuous_close(day, cas_eligible=True) or time(15, 30)


def market_open(now: datetime) -> bool:
    now = now.astimezone(IST)
    return trading_day(now.date()) is not False and OPEN <= now.time() < session_close(now.date())


def next_session_bar(now: datetime) -> datetime | None:
    """The first completed bar of the next session, or None when the calendar can't say."""
    now = now.astimezone(IST)
    day = now.date() if now.time() < FIRST_BAR else now.date() + timedelta(days=1)
    for _ in range(10):
        known = trading_day(day)
        if known is None:
            return None
        if known:
            return datetime.combine(day, FIRST_BAR, IST)
        day += timedelta(days=1)
    return None


def hm(value: datetime) -> str:
    return value.astimezone(IST).strftime("%H:%M")


def day_label(value: datetime) -> str:
    value = value.astimezone(IST)
    return f"{value:%a} {value.day} {value:%b}"


def block(state, reason, *, cutoff=None, started=None, finished=None, next_expected=None, coverage=None):
    iso = lambda v: v.astimezone(IST).isoformat() if v else None
    return {"state": state, "data_cutoff": iso(cutoff), "analysis_started": iso(started),
            "analysis_finished": iso(finished), "next_expected": iso(next_expected), "coverage": coverage,
            "reason": reason, "rule_version": VERSION}


def stamp(value):
    return parse_timestamp(value) if value else None


def intraday(now, *, cutoff, finished, worker, coverage=None, label="Chart scan", start_hint="Open scanner login."):
    """Five-minute jobs: chart shortlist, live moves and paper tests."""
    now = now.astimezone(IST)
    cutoff, finished = stamp(cutoff), stamp(finished)
    worker = worker or {}
    running = worker.get("state") == "running"
    started = stamp(worker.get("started_at")) if running else None
    planned = stamp(worker.get("next_at"))
    low = bool(coverage and coverage["total"] and coverage["done"] < MIN_COVERAGE * coverage["total"])
    failed_scan = None
    if low and cutoff:
        when = hm(cutoff) if cutoff.date() == now.date() else f"{hm(cutoff)} on {day_label(cutoff)}"
        failed_scan = f"Scan failed: {coverage['done']} of {coverage['total']} stocks priced at {when}."

    common = dict(cutoff=cutoff, started=started, finished=finished, coverage=coverage)

    if not market_open(now):
        if cutoff:
            reason = f"Market closed. Last data {hm(cutoff)} on {day_label(cutoff)}."
            if failed_scan:
                reason += " That scan failed: " + failed_scan.removeprefix("Scan failed: ")
        else:
            reason = "Market closed. No saved data yet."
        if trading_day(now.date()) is None:
            reason += f" The {now.year} NSE holiday list is not loaded, so weekdays are assumed to trade."
        return block("market_closed", reason, next_expected=next_session_bar(now), **common)
    if worker.get("state") == "error":
        return block("failed", f"The {label.lower()} worker stopped with an error. Restart it from the desk.", **common)
    if cutoff is None or cutoff.date() != now.date():
        if running:
            return block("updating", f"First {label.lower()} of the day in progress.", **common)
        if worker.get("state") == "waiting":
            return block("not_started", worker.get("message") or f"{label} is waiting to start.", **common)
        if now.time() < FIRST_BAR:
            return block("not_started", "The first five-minute bar closes at 09:20.", **common,
                         next_expected=datetime.combine(now.date(), FIRST_BAR, IST))
        reason = f"{label} not started today. {start_hint}".strip()
        if failed_scan:
            reason += " The last saved scan failed: " + failed_scan.removeprefix("Scan failed: ")
        return block("not_started", reason, **common)
    if failed_scan:
        return block("failed", failed_scan + " Results unavailable.", **common)
    close = datetime.combine(now.date(), session_close(now.date()), IST)
    if planned and planned > now:
        next_expected = planned
    else:
        base = max(filter(None, (finished, cutoff)))
        next_expected = base + CADENCE if base + CADENCE <= close + CADENCE else None
    common["next_expected"] = next_expected
    if now > cutoff + INTRADAY_STALE:
        minutes = int((now - cutoff).total_seconds() // 60)
        note = " A new run is in progress." if running else ""
        return block("stale", f"Data is {minutes} min old. Expected a new {label.lower()} every 5 minutes.{note}",
                      **common)
    if running:
        return block("updating", f"Updating. Showing results based on {hm(cutoff)}.", **common)
    return block("fresh", None, **common)


def daily_brief(now, *, finished, status, worker):
    """A brief covers its own date. Only explicit one-time alarms predict the next check."""
    now = now.astimezone(IST)
    finished = stamp(finished)
    worker = worker or {}
    running = worker.get("state") == "running"
    next_expected = stamp(worker.get("next_at"))
    common = dict(cutoff=finished, started=stamp(worker.get("started_at")) if running else None,
                  finished=finished, next_expected=next_expected)
    if worker.get("state") in {"error", "interrupted"} and status != "unavailable":
        return block("failed", "The quarterly brief stopped with an error.", **common)
    if running:
        return block("updating", "Checking the exchange calendar and filings.", **common)
    if finished is None:
        return block("not_started", "The quarterly brief has not run yet.", **common)
    if status == "unavailable":
        return block("failed", f"Every source failed at {hm(finished)} on {day_label(finished)}.", **common)
    if finished.date() != now.date():
        return block("stale", f"Showing the brief from {day_label(finished)} at {hm(finished)} IST.", **common)
    return block("fresh", None, **common)


def scan_coverage(scan):
    statuses = (scan.get("coverage") or {}).values()
    total = len(statuses)
    return {"done": total - sum(s in UNPRICED for s in statuses), "total": total} if total else None


def paused_alerts(scanner):
    if scanner["state"] in {"failed", "stale", "not_started"}:
        return {**scanner, "reason": "Scanner alerts paused. " + scanner["reason"]}
    return scanner


# Adapters: read the worker markers that already feed /api/workspace/activity.

def chart_freshness(scan, now):
    from .kite_capture_data import DATABASE
    from .workspace_activity import job_status

    worker = job_status(DATABASE, "charts", now)
    finished = scan.get("as_of")
    if finished and worker.get("review_of") == finished:
        finished = worker["last_published_at"]
    result = intraday(now, cutoff=scan.get("bar_end"), finished=finished, worker=worker, coverage=scan_coverage(scan))
    if not worker.get("next_at") and result["state"] in {"fresh", "updating", "stale"}:
        result["next_expected"] = None
    return result


def brief_freshness(brief, now):
    from .brief_schedule import pending_time
    from .exchange_brief import database
    from .workspace_activity import job_status

    worker = job_status(database(), "earnings", now)
    worker["next_at"] = pending_time(now)
    return daily_brief(now, finished=brief.get("as_of"), status=brief.get("status"), worker=worker)


def paper_freshness(report, now):
    from .kite_capture_data import DATABASE
    from .paper_trial import LEDGER
    from .workspace_activity import research_status, saved_result

    # A frequent ledger check can only evaluate prices through its latest captured candle.
    finished = report.get("as_of")
    capture = saved_result(DATABASE, "charts", stamp(finished)) if finished else None
    worker = research_status(LEDGER, "paper", now)
    result = intraday(now, cutoff=capture[1] if capture else None, finished=finished, worker=worker,
                      label="Paper test", start_hint="It starts with the chart scanner.")
    if not worker.get("next_at") and result["state"] in {"fresh", "updating", "stale"}:
        result["next_expected"] = None
    return result
