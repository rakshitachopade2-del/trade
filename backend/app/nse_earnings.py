"""Readers for NSE's published RSS, XBRL and dated stock-option contract files."""

import csv
import gzip
import html
import io
import json
import re
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree as ET

from .loader import IST

ARCHIVE = "https://nsearchives.nseindia.com"
EQUITIES = ARCHIVE + "/content/equities/EQUITY_L.csv"
CONTRACT = ARCHIVE + "/content/fo/NSE_FO_contract_{:%d%m%Y}.csv.gz"
CALENDAR = "https://www.nseindia.com/companies-listing/corporate-filings-event-calendar"
CALENDAR_API = "https://www.nseindia.in/api/event-calendar"
FEEDS = {
    "NSE board meetings": ("Board_Meetings", "NSE News - Board Meetings"),
    "NSE announcements": ("Online_announcements", "NSE News - Latest Announcements"),
    "NSE financial results": ("Financial_Results", "NSE News - Latest Financial Results"),
    "NSE integrated filings": ("Integrated_Filing_Financials", "NSE News - Latest INTEGRATED_FILING_FINANCIALS"),
}
DATE = (r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{4}|"
        r"\d{1,2}[- ](?:[A-Za-z]{3,9})[- ,]+\d{4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})")
QUARTER = re.compile(r"\b(?:quarter(?:ly)?|three[ -]months?|q[1-4])\b", re.I)
FINANCIAL = re.compile(r"\bfinancial results?\b|\bquarterly results?\b", re.I)
CANCEL = re.compile(r"\b(?:cancel(?:l?ed|lation)?|withdrawn|called off|postponed indefinitely)\b", re.I)
REVISED = re.compile(r"\b(?:reschedul\w*|postpon\w*|prepon\w*|revision|revised)\b", re.I)
MINUTES = re.compile(r"investor (?:meet|presentation)|conference call|earnings call|newspaper|transcript|trading window", re.I)
HOSTS = {"www.nseindia.com", "www.nseindia.in", "nsearchives.nseindia.com",
         "nsearchives.nseindia.in", "archives.nseindia.com"}
CAP = 16 * 1024 * 1024


def official_url(url):
    parsed = urlsplit(url)
    return parsed.scheme == "https" and parsed.netloc.lower() in HOSTS


def attachment(url):
    parsed = urlsplit(url)
    return (official_url(url) and parsed.path.lower().startswith("/corporate/")
            and parsed.path.lower().endswith((".xml", ".html", ".xhtml")))


class ArchiveRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not official_url(newurl):
            raise ValueError("Unexpected archive redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def read_url(url):
    if not official_url(url):
        raise ValueError("Expected an NSE download URL")
    request = Request(url, headers={"User-Agent": "TradeResearchDesk/1.0 (private RSS reader)", "Accept": "*/*"})
    with build_opener(ArchiveRedirect).open(request, timeout=12) as response:
        data = response.read(CAP + 1)
    if len(data) > CAP:
        raise ValueError("Download exceeds file size limit")
    return data


def parsed_date(value):
    value = value.strip().replace(",", "").replace("/", "-").replace(".", "-")
    for fmt in ("%Y-%m-%d", "%d-%b-%Y", "%d-%B-%Y", "%d-%m-%Y", "%d %B %Y",
                "%d %b %Y", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Unrecognised exchange date {value[:45]!r}")


def exchange_time(value):
    for fmt in ("%d-%b-%Y %H:%M:%S", "%d-%m-%Y %H:%M:%S"):
        try:
            return datetime.strptime(value.strip(), fmt).replace(tzinfo=IST)
        except ValueError:
            pass
    parsed = parsedate_to_datetime(value)
    if parsed.tzinfo is None:
        raise ValueError("RSS timestamp has no timezone")
    return parsed.astimezone(IST)


def date_after(pattern, text):
    match = re.search(pattern + r"\s*(" + DATE + r")\b", text, re.I)
    return parsed_date(match[1]) if match else None


def company_key(name):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\bltd\b", "limited", name.lower()))


def equity_names(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    reader.fieldnames = [k.strip() for k in (reader.fieldnames or [])]
    if not {"SYMBOL", "NAME OF COMPANY"} <= set(reader.fieldnames):
        raise ValueError("Unexpected NSE equity master columns")
    names = {}
    for row in reader:
        symbol = row["SYMBOL"].strip()
        for key in (company_key(row["NAME OF COMPANY"]), company_key(symbol)):
            if key:
                names[key] = symbol if names.get(key, symbol) == symbol else None
    if not names:
        raise ValueError("NSE equity master is empty")
    return names


def contract_symbols(blob, day):
    # NSE's contract file stores epoch seconds from 1980-01-01.
    epoch = date(1980, 1, 1)
    symbols = set()
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as compressed:
        data = compressed.read(80 * 1024 * 1024 + 1)
    if len(data) > 80 * 1024 * 1024:
        raise ValueError("Contract file exceeds decompressed size limit")
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    needed = {"FinInstrmNm", "OptnTp", "DelFlg", "TckrSymb", "StartDt", "XpryDt", "ElgbltyNrmlMkt"}
    if not needed.issubset(reader.fieldnames or ()):
        raise ValueError("Unexpected NSE contract-file columns")
    for row in reader:
        if (row["FinInstrmNm"] == "OPTSTK" and row["OptnTp"] in {"CE", "PE"} and row["DelFlg"] == "N"
                and row["ElgbltyNrmlMkt"] == "1"):
            start = epoch + timedelta(days=int(row["StartDt"]) // 86400)
            end = epoch + timedelta(days=int(row["XpryDt"]) // 86400)
            if start <= day <= end and row["TckrSymb"].strip():
                symbols.add(row["TckrSymb"].strip())
    if not symbols:
        raise ValueError("No listed stock options in the dated contract file")
    return symbols


def latest_contracts(today, fetch):
    for offset in range(8):
        day = today - timedelta(days=offset)
        if day.weekday() >= 5:
            continue
        url = CONTRACT.format(day)
        try:
            return contract_symbols(fetch(url), today), day, url
        except HTTPError as error:
            if error.code != 404:
                raise
    raise ValueError("No dated NSE contract file available within the past week")


def calendar_url(start, end):
    return f"{CALENDAR_API}?from_date={start:%d-%m-%Y}&to_date={end:%d-%m-%Y}"


def calendar_meetings(raw, eligible, start, end):
    """Cross-check meeting dates. Calendar summaries supply no publication clock."""
    rows = json.loads(raw)
    if not isinstance(rows, list):
        raise ValueError("Unexpected NSE event calendar format")
    matched = 0
    candidates = []
    for row in rows:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k].strip()
                                                for k in ("symbol", "date")):
            raise ValueError("Missing NSE event calendar symbol or date")
        day = parsed_date(row["date"])
        if not start <= day <= end:
            raise ValueError("NSE returned a meeting outside the requested date window")
        symbol = row["symbol"].strip().upper()
        if symbol not in eligible:
            continue
        matched += 1
        if any(row.get(key) is not None and not isinstance(row[key], str) for key in ("purpose", "bm_desc")):
            raise ValueError("Unexpected NSE meeting purpose")
        purpose, detail = (row.get(key) or "" for key in ("purpose", "bm_desc"))
        text = f"{purpose} {detail}".strip()
        results = re.search(r"\b(?:results?|financial statements?|financials)\b", text, re.I)
        annual_only = re.search(r"\b(?:annual|year ended|half[ -]year(?:ly)?)\b", text, re.I)
        unspecified = all(not field.strip() or re.fullmatch(
            r"(?:to consider )?(?:other business matters|board meeting(?: intimation)?)\.?", field.strip(), re.I
        ) for field in (purpose, detail))
        if unspecified or (results and (QUARTER.search(text) or not annual_only)):
            candidates.append(dict(symbol=symbol, event_date=day.isoformat(),
                                   purpose=purpose.strip() or detail.strip() or "Purpose unavailable"))
    return len(rows), matched, candidates


def xml(raw):
    if b"<!ENTITY" in raw.upper() or b"<!DOCTYPE" in raw.upper():
        raise ValueError("Unexpected document type in NSE XML")
    return ET.fromstring(raw)


def facts(raw):
    root = xml(raw)
    result = {}
    for node in root.iter():
        key = node.attrib.get("name", node.tag).split("}")[-1].split(":")[-1].lower()
        if len(node) == 0 and node.text:
            result.setdefault(key, node.text.strip())
    return result


def feed_url(name):
    return f"{ARCHIVE}/content/RSS/{FEEDS[name][0]}.xml"


def feed_items(raw, name, observed):
    channel = xml(raw).find("channel")
    if channel is None or (channel.findtext("title") or "").strip() != FEEDS[name][1]:
        raise ValueError("Unexpected NSE RSS channel")
    rebuilt = channel.findtext("lastBuildDate")
    if rebuilt:
        age = observed - exchange_time(rebuilt)
        if age < timedelta(0) or age > timedelta(hours=24):
            raise ValueError("RSS build time is outside the preceding 24 hours")
    return [dict((k, (item.findtext(k) or "").strip()) for k in ("title", "description", "link", "pubDate"))
            for item in channel.findall("item")]


def meeting_fields(text, fields, given_date=None):
    """Require a positive quarterly purpose. A dated revision can amend an existing confirmed notice."""
    remarks = fields.get("remarkswebsitedissemination", "")
    text = " ".join([text, remarks, fields.get("typeofintimation", ""), fields.get("agenda1", ""),
                     fields.get("reportingperiodtype", "")])
    prior = date_after(r"(?:original(?:ly)? (?:meeting date|scheduled (?:on|for))|previous meeting date|"
                       r"meeting (?:was |to be )?held on|meeting .*?previously scheduled (?:on|for)|rescheduled from)\s*[:\-]?", text)
    new_date = (date_after(r"(?:rescheduled|postponed|preponed)\s+(?:to|for)\s*", text)
                or date_after(r"rescheduled from\s*" + DATE + r"\s+to", text)
                or date_after(r"(?:will|shall) now be held on (?:[a-z]+,\s*)?", text))
    proposed = fields.get("dateofproposedmeeting")
    when = (new_date or (parsed_date(proposed) if proposed else None) or given_date
            or date_after(r"meeting date\s*[:\-]", text)
            or date_after(r"(?:scheduled to be held|will be held|being held|scheduled) on (?:[a-z]+,\s*)?", text))
    status = "cancelled" if CANCEL.search(text) else "rescheduled" if REVISED.search(text) else "scheduled"
    if status == "rescheduled" and not new_date and re.search(r"has been postponed\s*[. ]*$", text, re.I):
        status = "cancelled"
    if status == "cancelled":
        when = prior or when
    confirmed = bool(FINANCIAL.search(text) and QUARTER.search(text))
    period = date_after(r"(?:period ended|quarter ended|months ended)\s*[:\-]?", text)
    if period:
        period = period.isoformat()
    else:
        month = re.search(r"(?:quarter(?:ly)?|period|months?) (?:ending|ended) (?:on )?([a-z]{3,9}) (\d{4})", text, re.I)
        if month:
            # NSE sometimes identifies only the reporting month. Preserve that precision.
            for fmt in ("%B %Y", "%b %Y"):
                try:
                    period = datetime.strptime(f"{month[1]} {month[2]}", fmt).strftime("%Y-%m")
                    break
                except ValueError:
                    pass
    return when, prior, status, confirmed, period


def notice(symbol, day, status, confirmed, prior, period, source, url, published, observed):
    return dict(symbol=symbol, event_date=day.isoformat(), status=status, confirmed=confirmed,
                prior_date=prior.isoformat() if prior else None, period=period.isoformat() if isinstance(period, date) else period,
                title={"published": "Quarterly financial results filed", "rescheduled": "Quarterly results meeting rescheduled",
                       "scheduled": "Board meeting to consider quarterly results", "cancelled": "Results meeting cancelled"}[status],
                source=source, source_url=url, published_at=published.isoformat() if published else None,
                available_at=observed.isoformat())


def rss_notice(item, name, names, eligible, observed, fetch):
    symbol = names.get(company_key(item["title"]))
    if symbol not in eligible:
        return None
    published = exchange_time(item["pubDate"])
    if published > observed:
        raise ValueError("Future-dated RSS item")
    text = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", item["description"])).split())
    link = item["link"] if official_url(item["link"]) else feed_url(name)
    releases = name in {"NSE financial results", "NSE integrated filings"}
    if releases and published.date() < observed.date():
        return None
    if not releases and not (FINANCIAL.search(text) or re.search("board meeting|prior intimation", text, re.I)):
        return None
    if not releases and MINUTES.search(text) and not FINANCIAL.search(text):
        return None
    if name == "NSE announcements" and not re.search(r"board meeting|prior intimation|meeting date", text, re.I):
        return None
    details = facts(fetch(link)) if attachment(link) else {}
    attached_symbol = details.get("nsesymbol") or details.get("symbol")
    if attached_symbol and attached_symbol.upper() != symbol:
        raise ValueError("Filing symbol differs from RSS issuer")
    if releases:
        quarter = details.get("typeofreportingperiod", "") if details else text
        if not QUARTER.search(quarter):
            if not quarter or name == "NSE integrated filings" and not details:
                raise ValueError("Filing period could not be verified")
            return None
        date_text = details.get("dateofendofreportingperiod")
        period = parsed_date(date_text) if date_text else date_after(r"period ended\s*:", text)
        return notice(symbol, published.date(), "published", True, None, period, name, link, published, observed)
    if re.search(r"outcome of board meeting|board meeting outcome", text, re.I):
        return None
    day, prior, status, confirmed, period = meeting_fields(text, details)
    if not day or not confirmed and status == "scheduled":
        if FINANCIAL.search(text) or re.search("board meeting|prior intimation", text, re.I):
            if not QUARTER.search(text) and re.search(r"annual|year ended|half[ -]year", text, re.I):
                return None
            raise ValueError("Meeting date or quarterly period could not be verified")
        return None
    return notice(symbol, day, status, confirmed, prior, period, name, link, published, observed)


REPORT = ARCHIVE + "/archives/equities/bhavcopy/pr/PR{:%d%m%y}.zip"
ARCHIVE_SOURCE = "NSE daily board meetings and announcements"
ANN_ROW = re.compile(r"^[^:\r\n]+?\s+([A-Z0-9&_.-]+)\s+:\s+(.+)$", re.M)
BM_ROW = re.compile(r"^[^:\r\n]+?\s+([A-Z0-9&_.-]+)\s+:\s+(\d{2}-[A-Z]{3}-\d{4})\s+:\s+", re.M)


def report_meetings(blob, report_day, observed):
    """Read the exchange's dated BM + AN members. No quote data is extracted."""
    from zipfile import ZipFile

    url = REPORT.format(report_day)
    records, uncertain = [], []
    with ZipFile(io.BytesIO(blob)) as report:
        def member(prefix, heading):
            item = report.getinfo(f"{prefix}{report_day:%d%m%Y}.txt")
            if item.file_size > CAP:
                raise ValueError("Board-meeting report exceeds file size limit")
            body = report.read(item).decode("cp1252", errors="replace")
            first, sep, rest = body.partition("\n")
            if not sep or heading not in first:
                raise ValueError("Unexpected NSE board-meeting report columns")
            return rest.replace("\r", "")

        board = member("bm", "BM PURPOSE")
        anns = member("an", "ANNOUNCEMENTS")
    matches = list(BM_ROW.finditer(board))
    if board.strip() and not matches:
        raise ValueError("Board-meeting report rows could not be read")
    rows = [(m[1], parsed_date(m[2]), board[m.end():matches[i + 1].start() if i + 1 < len(matches) else None])
            for i, m in enumerate(matches)]
    # Announcements are a second representation of the notice and often identify
    # the reporting quarter even when the board-meetings table only says "period".
    for item in ANN_ROW.finditer(anns):
        text = item[2]
        if re.match(r"Board Meeting (?:Intimation|Rescheduled|Cancellation)\b", text, re.I):
            given = date_after(r"meeting to be held on", text)
            rows.append((item[1], given, text))
    for symbol, given, text in rows:
        if not FINANCIAL.search(text) and not (REVISED.search(text) or CANCEL.search(text)):
            continue
        day, prior, status, confirmed, period = meeting_fields(text, {}, given)
        if day and (confirmed or status != "scheduled"):
            event = notice(symbol, day, status, confirmed, prior, period, ARCHIVE_SOURCE, url, None, observed)
            event["reported_on"] = report_day.isoformat()
            records.append(event)
        elif given and FINANCIAL.search(text) and not re.search(r"annual|year ended|half[ -]year", text, re.I):
            uncertain.append((symbol, given.isoformat()))
    return records, uncertain
