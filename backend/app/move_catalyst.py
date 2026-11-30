"""Point-in-time news triage for an observed stock move against the Nifty 50."""

import math
import re
from datetime import datetime, timedelta
from urllib.parse import urlsplit

from .loader import parse_timestamp


RULE_VERSION = "market-move-catalyst-v3"
LOOKBACK_HOURS = 72
LARGE_MOVE_PP = 2.0
MAX_POLL_AGE = timedelta(minutes=45)
SOURCE_KINDS = {"company_filing", "news"}
CONCRETE = {"earnings_release", "specific_event"}
GENERAL = {"scheduled_results", "routine", "general"}
TIMELY = {"before_move", "during_move"}

QUARTER = r"\b(?:quarter(?:ly)?|q[1-4](?:\s?fy\s?\d{2,4})?|three months?)\b"
RESULT = r"\b(?:results?|earnings|profit|loss|revenue|financial statements?)\b"
SCHEDULE = (r"\b(?:prior intimation|intimation of (?:a |the )?board meeting|board meeting intimation|meeting (?:is |was )?(?:scheduled|rescheduled|to be held)|"
            r"to (?:inter alia )?(?:consider|discuss)|will (?:meet|consider)|(?:meeting|results) (?:date|calendar)|"
            r"results (?:meeting )?(?:scheduled|rescheduled|postponed|cancelled)|"
            r"upcoming (?:quarterly )?(?:results|earnings)|(?:to|will) (?:announce|report|release) (?:its )?(?:(?:quarterly |financial )?(?:results|earnings)|q[1-4]))\b")
EARNINGS_ACTION = (r"\b(?:reports?|reported|posts?|posted|announces?|announced|declares?|declared|"
                   r"releases?|released|files?|filed|submitted|approved|enclosed|enclosing)\b")
# An outcome can quote the meeting agenda as well as record the board's actual decision.
COMPLETED_RESULTS = (r"\b(?:has (?:considered and )?approved|approved and (?:declared|adopted)|"
                     r"hereby (?:submit|enclose)|have (?:approved|filed)|enclosed (?:herewith )?(?:are|is))\b")
FILED_STATEMENT = r"\b(?:audited|unaudited|standalone|consolidated) financial results for (?:the )?(?:quarter|three months) ended\b"
RECAP = (r"\b(?:shares?|stocks?|scrip|(?:stock|share) price)\s+(?:price\s+)?(?:\w+\s+){0,2}"
         r"(?:jump\w*|surge\w*|rall\w*|slid\w*|soar\w*|spik\w*|dip\w*|slip\w*|"
         r"gain\w*|tumb\w*|fall\w*|fell|rise\w*|rose|trade\w*|hit\w*|climb\w*|drop\w*|up|down)\b"
         r"|\b(?:price movement|unusual (?:price|volume)|top (?:gainers?|losers?)|stocks? in focus)\b")
CONFLICT = (r"\b(?:denies|denied|refutes|refuted|contradicts|retracts|retracted|withdraws (?:its )?"
            r"(?:statement|announcement)|(?:report|reports|rumours?|rumors?) (?:is|are) (?:false|incorrect)|"
            r"no (?:such |new )?(?:order|contract|deal) (?:has been|was) (?:awarded|signed|received))\b")
SPECULATION = (r"\b(?:rumou?rs?|unconfirmed|unverified|speculat\w*|may|might|could|in talks|"
               r"propos(?:al|ed|es)|likely to|expected to|expects? to|considering|plans? to|seeks? to|set to|"
               r"(?:did|has|have|was|were) not (?:yet )?(?:report|file|declare|publish|release)\w*|not (?:yet )?(?:published|released)|"
               r"will (?:win|sign|secure|receive|bag|approve|cut|lift)|earnings preview|results preview|estimates? (?:for|ahead of))\b")
CONCRETE_EVENT = (
    r"\b(?:wins?|won|secures?|secured|bags?|bagged|receives?|received|awarded|signs?|signed|"
    r"terminates?|terminated|loses?|lost|cancels?|cancelled)\s+(?:\w+\s+){0,6}"
    r"(?:orders?|contracts?|deal|(?:licen[cs]e|regulatory|fda) approval|letter of (?:award|acceptance))\b"
    r"|\b(?:orders?|contracts?)\s+(?:(?:has been|was|is)\s+)?(?:awarded|signed|terminated|cancelled)\b"
    r"|\b(?:approves?|approved|completes?|completed|blocks?|blocked)\s+(?:\w+\s+){0,5}(?:merger|acquisition|buyback|demerger)\b"
    r"|\b(?:raises?|raised|cuts?|cut|lowers?|lowered|withdraws?|withdrew|revises?|revised)\s+(?:\w+\s+){0,3}guidance\b"
    r"|\b(?:raises?|raised|cuts?|cut|imposes?|imposed|lifts?|lifted|abolishes?|abolished)\s+"
    r"(?:\w+\s+){0,4}(?:dut(?:y|ies)|tariffs?|levy|ban|tax(?:es)?)\b"
    r"|\b(?:suspends?|suspended|revokes?|revoked)\s+(?:\w+\s+){0,4}(?:operations|licen[cs]e|approval)\b"
)
EVENT_QUALIFIER = (r"\b(?:no|not|never|without|whether|unless|if|would|will|intends? to|"
                   r"to (?:be awarded|sign|receive|win|secure|bag|award|approve|raise|cut|lift|suspend)|"
                   r"(?:plans?|proposal|intention|possibility|consideration) (?:for|of)|"
                   r"subject to (?:approval|confirmation)|conditional upon)\b|n[’']t\b")
ROUTINE = (r"\b(?:trading window|(?:investors?[’']?|analysts?[’']?) (?:meet(?:ing)?s?|presentations?)|"
           r"newspaper (?:advertisements?|publications?)|compliance certificates?|loss of share certificates?|"
           r"duplicate (?:share )?certificate|annual general meeting|change in (?:registered office|address)|"
           r"earnings call (?:schedule|transcript)|conference call (?:schedule|transcript))\b")
BROAD = (r"\b(?:market (?:roundup|wrap|outlook|commentary|sentiment)|sector (?:outlook|roundup)|"
         r"industry (?:outlook|roundup)|general (?:business|market|sector|company) update|"
         r"broader market|brokerage (?:outlook|commentary)|analyst (?:outlook|commentary)|"
         r"(?:favou?red|preferred) (?:for|on|over)\b.{0,160}\bsays)\b")


def _timestamp(value):
    if isinstance(value, datetime):
        value = value.isoformat()
    return parse_timestamp(value)


def _optional_time(value):
    try:
        return _timestamp(value)
    except ValueError:
        return None


def _url(value):
    try:
        parsed = urlsplit(value or "")
        return parsed.scheme == "https" and bool(parsed.hostname)
    except (ValueError, TypeError):
        return False


def _event_claim(text):
    """Test asserted events in their own clause so an unrelated meeting or proposal cannot mask them."""
    provisional = None
    for clause in re.split(r"[;\n]|(?<=[.!?])\s+|\s+(?:but|whereas|while)\s+", text):
        for match in re.finditer(CONCRETE_EVENT, clause):
            # Negation before the verb or inside its object can reverse the meaning of an apparent award.
            assertion = clause[:match.end()]
            if (re.search(EVENT_QUALIFIER, assertion) or re.search(SPECULATION, assertion)
                    or re.search(r"\b(?:if|subject to approval|conditional upon)\b", clause[match.end():])):
                provisional = "unconfirmed"
            else:
                return "specific_event"
    return provisional


def _classification(item):
    title = (item.get("title") or "").lower()
    summary = (item.get("summary") or "").lower()
    text = " ".join((title + " " + summary).split())
    kind = item.get("source_kind")
    if kind not in SOURCE_KINDS or not item.get("source") or not _url(item.get("url")):
        return "unknown"
    if re.search(CONFLICT, text):
        return "conflict"
    recap = kind == "news" and re.search(RECAP, title)
    event_text = summary if recap else title + "\n" + summary
    # A date with the month of May carries no implication of uncertainty.
    event_text = re.sub(r"\b(?:\d{1,2}[- /]may|may[- /]\d{1,4})\b", "", event_text)
    event = _event_claim(event_text)
    if event:
        return event
    quarter_results = re.search(QUARTER, text) and re.search(RESULT, text)
    if kind == "company_filing" and quarter_results and re.search(COMPLETED_RESULTS, text) and not re.search(ROUTINE, text):
        return "earnings_release"
    without_dates = re.sub(r"\b(?:\d{1,2}[- /]may|may[- /]\d{1,4})\b", "", text)
    if re.search(SPECULATION, without_dates):
        return "unconfirmed"
    if re.search(SCHEDULE, text) and re.search(RESULT, text):
        return "scheduled_results"
    if recap:
        return "price_recap"
    if re.search(ROUTINE, text):
        return "routine"
    if quarter_results and (re.search(EARNINGS_ACTION, text) or (kind == "company_filing" and re.search(FILED_STATEMENT, text))):
        return "earnings_release"
    if re.search(RECAP, text):
        return "price_recap"
    if re.search(BROAD, text):
        return "general"
    return "unknown"


def _timing(published, start, end):
    if published is None:
        return "unknown"
    if published < start - timedelta(hours=LOOKBACK_HOURS):
        return "outside_lookback"
    if published <= start:
        return "before_move"
    if published < end:
        return "during_move"
    return "after_move"


def _known_evidence(symbol, evidence, start, end, scan, as_of):
    known = []
    for item in evidence:
        if item.get("symbol") != symbol or item.get("scope") != "company":
            continue
        seen = _optional_time(item.get("first_seen_at"))
        published = _optional_time(item.get("published_at"))
        if seen is None or seen > as_of or (published and published > as_of):
            continue
        row = {**item, "first_seen_at": seen.isoformat(), "published_at": published.isoformat() if published else None,
               "classification": _classification(item), "timing": _timing(published, start, end),
               "available_at_scan": seen <= scan and (published is None or published <= scan)}
        known.append(row)
    known.sort(key=lambda row: (row["published_at"] or "", row["first_seen_at"], row.get("id") or ""), reverse=True)
    return known


def _coverage(rows, start, end, as_of):
    latest = {}
    for row in rows:
        source = row.get("source")
        checked = _optional_time(row.get("checked_at"))
        if not source or (checked and checked > as_of):
            continue
        if checked is None and row.get("status") != "unchecked":
            continue
        previous = latest.get(source)
        if previous and (checked is None or (previous[0] and previous[0] > checked)):
            continue
        latest[source] = (checked, row)

    public_rows = []
    ready_kinds = set()
    searched_at = {}
    full_history = True
    every_source_ok = bool(latest)
    oldest = start - timedelta(hours=LOOKBACK_HOURS)
    for checked, row in latest.values():
        status = row.get("status")
        if status == "ok" and checked and as_of - checked > MAX_POLL_AGE:
            status = "stale"
        continuous_from = _optional_time(row.get("covered_from"))
        begins = continuous_from or _optional_time(row.get("oldest_published_at"))
        latest_publication = _optional_time(row.get("latest_published_at"))
        # A later poll can roll past the observation, or contain only items older than the lookback.
        overlaps = checked and begins and begins <= min(end, checked) and checked >= oldest and (
            continuous_from or (latest_publication and max(oldest, begins) <= latest_publication <= checked))
        ok = bool(status == "ok" and checked and checked >= end and overlaps)
        kind = row.get("source_kind")
        if (kind in SOURCE_KINDS and checked and as_of - checked <= MAX_POLL_AGE and overlaps
                and status in {"ok", "partial"}):
            # A recent partial poll can support a scoped search result even if it predates the final candle.
            searched_at[kind] = max(checked, searched_at.get(kind, checked))
        if ok:
            ready_kinds.add(kind)
        every_source_ok = every_source_ok and ok
        full_history = bool(full_history and begins and begins <= oldest)
        public_rows.append({**row, "status": status})
    current = ready_kinds.issuperset(SOURCE_KINDS)
    if current and every_source_ok and full_history:
        coverage_status = "complete"
    elif any(row.get("status") in {"ok", "partial", "stale"} for row in public_rows):
        coverage_status = "partial"
    else:
        coverage_status = "unavailable"
    return public_rows, coverage_status, current, searched_at


def _lead_item(evidence):
    """Select once for both the news note and the existing size review. Input is newest first."""
    timely = [row for row in evidence if row["timing"] in TIMELY]
    concrete = [row for row in timely if row["classification"] in CONCRETE]
    for candidates in (
        (row for row in timely if row["classification"] == "conflict"),
        (row for row in concrete if row["timing"] == "before_move"),
        concrete,
        (row for row in timely if row["classification"] in {"unknown", "unconfirmed"}),
        (row for row in evidence if row["timing"] == "unknown"),
        (row for row in timely if row["classification"] in GENERAL),
        (row for row in timely if row["classification"] == "price_recap"),
        (row for row in evidence if row["timing"] == "after_move"),
    ):
        lead = next(iter(candidates), None)
        if lead:
            return lead
    return None


def _decision(lead, coverage_status, current, excess):
    category = lead["classification"] if lead and lead["timing"] in TIMELY else None
    if category == "conflict":
        return "uncertain", None, "A timely source disputes or retracts a claim. Verify the underlying disclosures."
    if category in CONCRETE:
        subject = "A quarterly results release" if category == "earnings_release" else "A specific company-linked development"
        timing = ("was public by the starting close." if lead["timing"] == "before_move"
                  else "was published during the move and could only bear on the remaining portion.")
        reason = f"{subject} {timing} Its contribution to the move's size or direction is unknown."
        if coverage_status != "complete":
            reason += " Other developments may be missing from the checked sources."
        return "specific_event", None, reason
    if category in {"unknown", "unconfirmed"} or (lead and lead["timing"] == "unknown"):
        return "uncertain", None, "A matched item has unconfirmed content, unclear significance or unknown publication timing."
    general = category in GENERAL
    if not current:
        return "insufficient_coverage", None, "Filing or news checks are incomplete for the observation window. A more specific event may exist."
    large = excess is not None and abs(excess) >= LARGE_MOVE_PP
    if coverage_status == "partial":
        flag = "large_move_partial_general" if general and large else None
        if flag:
            return "insufficient_coverage", flag, ("The move crossed the size threshold, and only routine or general context surfaced in "
                                                   "the timely items. Some source checks or parts of the lookback are missing. A more specific event may exist.")
        return "insufficient_coverage", None, "Some source checks or parts of the lookback are missing. A more specific event may exist."
    if general:
        flag = "large_move_general_only" if large else None
        reason = "Only routine, scheduled or general information surfaced among timely substantive items in the checked feeds."
        if flag:
            reason += " The size of the Nifty-relative move warrants review."
        return "general_only", flag, reason
    if category == "price_recap":
        return "no_match", None, "The timely coverage describes the share-price move without identifying an independent event."
    return "no_match", None, "No timely company-linked development surfaced in the checked feeds."


NEWS_NOTES = {
    "earnings_release": ("specific", "Quarterly results released", "Potentially material",
                         "Reported earnings can change expectations about the company's profits."),
    "specific_event": ("specific", "Company development reported", "Potentially material",
                       "The report describes a specific business or policy change. Its effect on the share price is unknown."),
    "scheduled_results": ("routine", "Results meeting notice", "Limited new information",
                          "The notice concerns the timing of results. The earnings figures remain unknown from this notice."),
    "routine": ("routine", "Routine company notice", "Limited new information",
                "The notice gives a company update with little evidence about a change in business value."),
    "general": ("routine", "General market commentary", "Limited company-specific information",
                "The report gives broader context. Its relevance to this particular move is unclear."),
    "conflict": ("uncertain", "Conflicting reports", "Unknown",
                 "A source disputes or retracts an earlier claim. Its relevance to the move is unresolved."),
    "unconfirmed": ("uncertain", "Unconfirmed report", "Unknown",
                    "The source describes a possible development. Confirmation and price impact are unknown."),
    "unknown": ("uncertain", "News significance unclear", "Unknown",
                "The available item gives too little verified detail to judge its relevance."),
    "price_recap": ("no_match", "Price recap only", "Unknown",
                    "Coverage describes the price change. A separate event that could explain it remains unidentified."),
    "after_move": ("no_match", "News published after the move", "Unknown",
                   "The item became public after the measured move had finished. The search found no earlier explanation."),
    "unknown_time": ("uncertain", "News timing unverified", "Unknown",
                     "The source's publication time is unknown, so its relevance to this move is uncertain."),
}


def _news_context(lead, searched_at, coverage_status):
    source_item = None
    if lead:
        category = {"after_move": "after_move", "unknown": "unknown_time"}.get(lead["timing"], lead["classification"])
        kind, label, impact, explanation = NEWS_NOTES[category]
        source_item = {key: lead.get(key) for key in ("published_at", "first_seen_at", "timing")}
        source_item.update(title=lead.get("title") or "Company report", summary=lead.get("summary") or "",
                           source_label=lead.get("source_label") or lead.get("source") or "Unverified source",
                           url=lead["url"] if _url(lead.get("url")) else None)
        if lead["timing"] == "during_move":
            explanation += " It appeared during the move and could affect only the remaining portion."
    elif searched_at:
        kind, label, impact = "no_match", "No matching news found", "Unknown"
        latest = max(searched_at.values())
        explanation = f"The checked sources yielded no timely company-specific item. Latest usable check at {latest:%H:%M} IST."
    else:
        kind, label, impact = "unchecked", "News check unavailable", "Unknown"
        explanation = "No usable source check covered this observation. The cause remains open."

    if coverage_status != "complete" and kind != "unchecked":
        if searched_at.keys() == {"news"}:
            explanation += " Filing coverage is missing."
        elif searched_at.keys() == {"company_filing"}:
            explanation += " Business news coverage is missing."
        else:
            explanation += " Source coverage is incomplete."
    return dict(kind=kind, label=label, impact=impact, explanation=explanation, lead=source_item)


def _assessment(known, coverage, start, end, as_of, excess):
    rows, status, current, searched_at = _coverage(coverage, start, end, as_of)
    lead = _lead_item(known)
    verdict, flag, reason = _decision(lead, status, current, excess)
    return {"status": verdict, "reason": reason, "review_flag": flag, "coverage_status": status, "coverage": rows,
            "news_context": _news_context(lead, searched_at, status)}


def assess_catalyst(symbol, move_start, move_end, observed_at, excess_pp, evidence, coverage, *,
                    review_as_of=None, review_coverage=None, review_evidence=None):
    """Assess an observed move at its original cutoff, optionally showing subsequent source discovery."""
    start, end, scan = map(_timestamp, (move_start, move_end, observed_at))
    review = _timestamp(review_as_of) if review_as_of is not None else scan
    if not start < end <= scan <= review:
        raise ValueError("Expected increasing move, observation, and review timestamps.")
    excess = float(excess_pp) if excess_pp is not None else None
    if excess is not None and not math.isfinite(excess):
        raise ValueError("Expected a finite Nifty-relative return in percentage points.")
    known = _known_evidence(symbol, evidence, start, end, scan, review)
    original = [row for row in known if row["available_at_scan"]]
    coverage = list(coverage)
    result = {**_assessment(original, coverage, start, end, scan, excess), "evidence": original, "symbol": symbol,
              "rule_version": RULE_VERSION, "move_start": start.isoformat(), "move_end": end.isoformat(),
              "observed_at": scan.isoformat(), "excess_pp": excess, "threshold_pp": LARGE_MOVE_PP,
              "lookback_hours": LOOKBACK_HOURS, "later_review": None}
    if review > scan:
        if review_evidence is not None:
            # The latest source view excludes articles corrected or withdrawn since the original observation.
            known = _known_evidence(symbol, review_evidence, start, end, scan, review)
        rows = review_coverage if review_coverage is not None else coverage
        result["later_review"] = {**_assessment(known, rows, start, end, review, excess), "as_of": review.isoformat(),
                                  "evidence": [row for row in known if not row["available_at_scan"]]}
    return result
