"""Personal RSS reader for the catalyst screen. Only capture() contacts the sources."""

import csv
import hashlib
import html
import io
import json
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import exchange_brief, nse_earnings as nse
from .loader import IST

VERSION = "catalyst-rss-v1.1"
POLL_INTERVAL = timedelta(minutes=15)
MAX_POLL_AGE = 3 * POLL_INTERVAL
MAX_FEED_AGE = timedelta(days=1)


@dataclass(frozen=True)
class Feed:
    key: str
    label: str
    kind: str
    url: str
    channel: str
    item_hosts: tuple[str, ...]


FEEDS = (
    Feed("nse_announcements", "NSE announcements", "company_filing", nse.feed_url("NSE announcements"),
         nse.FEEDS["NSE announcements"][1], tuple(nse.HOSTS)),
    Feed("nse_integrated", "NSE integrated financial filings", "company_filing", nse.feed_url("NSE integrated filings"),
         nse.FEEDS["NSE integrated filings"][1], tuple(nse.HOSTS)),
    # https://www.ndtv.com/rss (personal RSS use, NDTV.com attribution).
    Feed("ndtv_business", "NDTV.com · NDTV Profit", "news", "https://feeds.feedburner.com/ndtvprofit-latest",
         "NDTV Profit - Latest", ("www.ndtvprofit.com", "www.ndtv.com")),
    # https://newsonair.gov.in/copyright-policy/ (private, personal use).
    Feed("akashvani_business", "Akashvani News · Business", "news", "https://newsonair.gov.in/category/business/feed/",
         "Business | Akashvani News", ("newsonair.gov.in", "www.newsonair.gov.in")),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS catalyst_rosters (
    day TEXT PRIMARY KEY, observed_at TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS catalyst_checks (
    source TEXT NOT NULL, checked_at TEXT NOT NULL, data TEXT NOT NULL, PRIMARY KEY(source,checked_at));
CREATE TABLE IF NOT EXISTS catalyst_items (
    id TEXT NOT NULL, seen_at TEXT NOT NULL, published_at TEXT NOT NULL, symbol TEXT,
    content_hash TEXT NOT NULL, data TEXT NOT NULL, PRIMARY KEY(id,seen_at));
CREATE INDEX IF NOT EXISTS catalyst_symbol_publication ON catalyst_items(symbol,published_at);
"""

# Only reviewed short names. Bare exchange tickers and conglomerate surnames are ambiguous.
SHORT_NAMES = {
    "LUPIN": ("Lupin",), "INFY": ("Infosys",), "TCS": ("TCS",), "WIPRO": ("Wipro",),
    "GODFRYPHLP": ("Godfrey Phillips",), "SYRMA": ("Syrma SGS",), "BHARTIARTL": ("Bharti Airtel",),
    "SBIN": ("State Bank of India",), "LT": ("Larsen and Toubro",), "BHEL": ("BHEL",),
    "APLAPOLLO": ("APL Apollo",), "KOTAKBANK": ("Kotak Mahindra Bank",),
}
WATCH_LIST = re.compile(r"\b(?:stocks? to (?:buy|sell|watch)|stocks? in (?:focus|the news)|"
                        r"top (?:stock picks|gainers|losers)|market (?:roundup|wrap))\b|"
                        r"^(?:(?:stock |share )?market (?:today|live)|(?:opening|closing) bell)\b", re.I)
AFFILIATE = re.compile(r"^(?:asset management|mutual fund|securities|general insurance|life insurance|"
                       r"capital markets|wealth management|home finance)\b")
# NSE's equity master includes separately listed subsidiaries. Longer overlapping issuer names
# (including ineligible names) shadow the shorter issuer name for publisher headlines.


def stamp(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        raise ValueError("Expected an offset-aware catalyst timestamp")
    return value.astimezone(IST).isoformat(timespec="microseconds")


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Unexpected publisher RSS redirect")


def fetch_public(url):
    if nse.official_url(url):
        return nse.read_url(url)
    if url not in {feed.url for feed in FEEDS if feed.kind == "news"}:
        raise ValueError("Unknown RSS feed")
    request = Request(url, headers={"User-Agent": "TradeResearchDesk/1.0 (personal RSS reader)"})
    with build_opener(NoRedirect).open(request, timeout=8) as response:
        body = response.read(4 * 1024 * 1024 + 1)
    if len(body) > 4 * 1024 * 1024:
        raise ValueError("RSS response exceeds size limit")
    return body


def words(value):
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold().replace("&", " and ")))


def roster(db, started, clock, fetch):
    day = started.date().isoformat()
    saved = db.execute("SELECT data FROM catalyst_rosters WHERE day=?", (day,)).fetchone()
    if saved:
        return json.loads(saved[0])
    eligible, contract_date, contract_url = nse.latest_contracts(started.date(), fetch)
    raw = fetch(nse.EQUITIES)
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if not {"SYMBOL", "NAME OF COMPANY"} <= set(reader.fieldnames or ()):
        raise ValueError("Unexpected NSE equity master")
    names = {row["SYMBOL"].strip(): row["NAME OF COMPANY"].strip() for row in reader}
    if not eligible.intersection(names):
        raise ValueError("No eligible issuer names in NSE equity master")
    data = dict(eligible=sorted(eligible), names=names, contract_date=contract_date.isoformat(),
                contract_url=contract_url, name_master_url=nse.EQUITIES,
                name_master_hash=hashlib.sha256(raw).hexdigest(), observed_at=stamp(clock()))
    with db:
        db.execute("INSERT OR IGNORE INTO catalyst_rosters VALUES (?,?,?)", (day, data["observed_at"], json.dumps(data)))
    return json.loads(db.execute("SELECT data FROM catalyst_rosters WHERE day=?", (day,)).fetchone()[0])


class Issuers:
    def __init__(self, data):
        self.data = data
        self.eligible = set(data["eligible"])
        self.exchange_names = {}
        by_alias = {}
        for symbol, name in data["names"].items():
            key = nse.company_key(name)
            self.exchange_names[key] = symbol if self.exchange_names.get(key, symbol) == symbol else None
            full = words(name)
            stem = re.sub(r" (?:limited|ltd)$", "", full)
            aliases = {full, *map(words, SHORT_NAMES.get(symbol, ()))}
            if " " in stem:
                aliases.add(stem)
            for alias in aliases:
                by_alias.setdefault(alias, set()).add(symbol)
        self.aliases = by_alias
        self.max_words = max(len(alias.split()) for alias in by_alias)

    def mentions(self, text):
        tokens = words(text).split()
        found = set()
        i = 0
        while i < len(tokens):
            for stop in range(min(i + self.max_words, len(tokens)), i, -1):
                match = self.aliases.get(" ".join(tokens[i:stop]))
                if match:
                    if AFFILIATE.match(" ".join(tokens[stop:])):
                        found.add(None)
                    else:
                        found.update(match)
                    i = stop
                    break
            else:
                i += 1
        return found

    def match(self, title, summary, official):
        if official:
            symbol = self.exchange_names.get(nse.company_key(title))
        else:
            if WATCH_LIST.search(title):
                return None
            found = self.mentions(title)
            # The headline must name one issuer. A snippet naming a different issuer
            # could be reporting a peer comparison, so leave the attribution unknown.
            if len(found) != 1 or self.mentions(summary) - found:
                return None
            symbol = next(iter(found))
        return symbol if symbol in self.eligible else None


def check(feed):
    return dict(source=feed.key, source_label=feed.label, source_kind=feed.kind, url=feed.url,
                status="unchecked", checked_at=None, latest_published_at=None, oldest_published_at=None,
                feed_built_at=None, item_count=0, matched_count=0, detail="No source check by this time.",
                rule_version=VERSION)


def clean(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", value or "")).split())


def parse_feed(raw, feed, observed, issuers):
    channel = nse.xml(raw).find("channel")
    if channel is None or clean(channel.findtext("title")) != feed.channel:
        raise ValueError("Unexpected RSS channel")
    rows = channel.findall("item")
    if not rows:
        raise ValueError("Publisher returned an empty RSS channel")
    built = channel.findtext("lastBuildDate")
    built = nse.exchange_time(built) if built else None
    if built and built > observed:
        raise ValueError("Feed build timestamp is in the future")
    items, publications = [], []
    missing_dates = missing_links = 0
    for row in rows:
        title, summary = clean(row.findtext("title")), clean(row.findtext("description"))
        try:
            published = nse.exchange_time((row.findtext("pubDate") or "").strip())
            if published > observed:
                raise ValueError("Future publication")
        except (ValueError, TypeError, OverflowError):
            missing_dates += 1
            continue
        publications.append(published)
        url = (row.findtext("link") or "").strip()
        parts = urlsplit(url)
        official = feed.kind == "company_filing"
        symbol = issuers.match(title, summary, official)
        if parts.scheme != "https" or parts.netloc not in feed.item_hosts or not parts.path.strip("/") or (
                official and not parts.path.lower().startswith("/corporate/")):
            missing_links += int(symbol is not None)
            continue
        body_hash = digest([title, summary, url, stamp(published), symbol])
        items.append(dict(id=digest([feed.key, url]), content_hash=body_hash, source=feed.key,
                          source_label=feed.label, source_kind=feed.kind, source_url=feed.url, url=url,
                          title=title[:320], summary=summary[:420], published_at=stamp(published),
                          first_seen_at=stamp(observed), symbol=symbol, scope="company",
                          company_name=issuers.data["names"].get(symbol), rule_version=VERSION,
                          universe_as_of=issuers.data["contract_date"], universe_url=issuers.data["contract_url"],
                          matched_by="exchange_issuer" if official else "one_recognized_issuer_in_headline"))
    newest = max(publications, default=None)
    freshness = built or newest
    stale = freshness is None or observed - freshness > MAX_FEED_AGE
    roster_gap = len(issuers.eligible - issuers.data["names"].keys())
    matched = len({item["id"] for item in items if item["symbol"]})
    previous_weekday = observed.date() - timedelta(days=1)
    while previous_weekday.weekday() >= 5:
        previous_weekday -= timedelta(days=1)
    old_roster = date.fromisoformat(issuers.data["contract_date"]) < previous_weekday
    status = "partial" if missing_dates or missing_links or roster_gap or old_roster else "ok"
    detail = (f"{matched} eligible issuer items with direct links among {len(rows)} rolling RSS entries. "
              f"{missing_dates} entries with unusable times, {missing_links} matched entries without item links, "
              f"{roster_gap} missing issuer names. The contract file is dated {issuers.data['contract_date']}. "
              "Broader news coverage is unknown.")
    if old_roster:
        detail += " The contract file predates the previous weekday."
    if stale:
        detail += " Feed has no build or publication within 24 hours."
    coverage = dict(check(feed), status="stale" if stale else status, detail=detail,
                    checked_at=stamp(observed), feed_built_at=stamp(built) if built else None, item_count=len(rows),
                    latest_published_at=stamp(newest) if newest else None,
                    oldest_published_at=stamp(min(publications)) if publications else None,
                    matched_count=matched, universe_count=len(issuers.eligible), universe_as_of=issuers.data["contract_date"])
    return items, coverage


def verify_quarterly(db, item, clock, fetch):
    """Cache the facts for this RSS version and published attachment. Never infer a quarter from its title."""
    rss_hash = item["content_hash"]
    prior = db.execute("SELECT data FROM catalyst_items WHERE id=? ORDER BY seen_at DESC LIMIT 1", (item["id"],)).fetchone()
    prior = json.loads(prior[0]) if prior else {}
    verification = prior.get("attachment") if prior.get("rss_hash") == rss_hash else None
    if verification is None:
        raw = fetch(item["url"])
        received = stamp(clock())
        facts = nse.facts(raw)
        symbol = (facts.get("nsesymbol") or facts.get("symbol") or "").upper()
        if symbol and symbol != item["symbol"]:
            item.update(symbol=None, company_name=None, first_seen_at=received,
                        content_hash=digest([rss_hash, "issuer_mismatch"]))
            raise ValueError("attachment issuer differs from the feed")
        period = facts.get("typeofreportingperiod", "").strip()
        quarter_end = facts.get("dateofendofreportingperiod")
        end = nse.parsed_date(quarter_end) if quarter_end else None
        quarterly = bool(symbol and period.casefold() == "quarterly" and end
                         and end <= datetime.fromisoformat(item["published_at"]).date())
        verification = dict(sha256=hashlib.sha256(raw).hexdigest(), observed_at=received,
                            reporting_period=period, period_end=end.isoformat() if end else None,
                            quarterly_verified=quarterly, symbol=symbol)
    item.update(rss_hash=rss_hash, attachment=verification,
                first_seen_at=max(item["first_seen_at"], verification["observed_at"]),
                content_hash=digest([rss_hash, verification["sha256"]]))
    if verification["quarterly_verified"]:
        item["summary"] = f"Published quarterly financial results for the period ended {verification['period_end']}. " + item["summary"]


def capture(path=None, *, force=False, clock=exchange_brief.now_ist, fetch=fetch_public, wait=True):
    """Refresh due feeds. A failed attempt gets its own check and never erases prior items."""
    from .earnings_release_sources import locked

    path = Path(path) if path is not None else exchange_brief.database()
    with closing(exchange_brief.connect(path)) as db, locked(path.with_suffix(".catalyst.lock"), wait=wait):
        started = clock().astimezone(IST)
        db.executescript(SCHEMA)
        checks = latest_checks(db, started)
        due = [feed for feed in FEEDS if force or not checks[feed.key]["checked_at"]
               or started - datetime.fromisoformat(checks[feed.key]["checked_at"]) >= POLL_INTERVAL]
        if not due:
            return list(checks.values())
        try:
            issuers = Issuers(roster(db, started, clock, fetch))
            roster_error = None
        except exchange_brief.READ_ERRORS as exc:
            roster_error = f"Issuer roster unavailable: {exc}"
        for feed in due:
            items = []
            try:
                if roster_error:
                    raise ValueError(roster_error)
                raw = fetch(feed.url)
                observed = clock().astimezone(IST)
                items, coverage = parse_feed(raw, feed, observed, issuers)
                if feed.key == "nse_integrated":
                    failures = 0
                    for item in items:
                        if item["symbol"] and nse.attachment(item["url"]):
                            try:
                                verify_quarterly(db, item, clock, fetch)
                            except exchange_brief.READ_ERRORS:
                                failures += 1
                    coverage["checked_at"] = stamp(clock())
                    if failures:
                        coverage["status"] = "partial" if coverage["status"] == "ok" else coverage["status"]
                        coverage["detail"] += f" {failures} linked financial documents could not be verified."
                        coverage["matched_count"] = len({item["id"] for item in items if item["symbol"]})
            except exchange_brief.READ_ERRORS as exc:
                coverage = dict(check(feed), status="failed", checked_at=stamp(clock()), detail=str(exc)[:320])
            with db:
                # Serialize the latest-content test and revision write across collectors.
                db.execute("BEGIN IMMEDIATE")
                for item in items:
                    prior = db.execute("SELECT content_hash,seen_at FROM catalyst_items WHERE id=? ORDER BY seen_at DESC LIMIT 1",
                                       (item["id"],)).fetchone()
                    if prior and (prior[0] == item["content_hash"] or prior[1] >= item["first_seen_at"]):
                        continue
                    if item["symbol"] or prior:
                        db.execute("INSERT OR IGNORE INTO catalyst_items VALUES (?,?,?,?,?,?)",
                                   (item["id"], item["first_seen_at"], item["published_at"], item["symbol"],
                                    item["content_hash"], json.dumps(item)))
                db.execute("INSERT OR IGNORE INTO catalyst_checks VALUES (?,?,?)",
                           (feed.key, coverage["checked_at"], json.dumps(coverage)))
            checks[feed.key] = coverage
    return list(checks.values())


def latest_checks(db, as_of):
    result = {feed.key: check(feed) for feed in FEEDS}
    if db is None:
        return result
    for key in result:
        row = db.execute("SELECT data FROM catalyst_checks WHERE source=? AND checked_at<=? ORDER BY checked_at DESC LIMIT 1",
                         (key, stamp(as_of))).fetchone()
        if row:
            data = json.loads(row[0])
            if data["status"] in ("ok", "partial") and as_of - datetime.fromisoformat(data["checked_at"]) > MAX_POLL_AGE:
                data.update(status="stale", detail=f"Last RSS check is over {int(MAX_POLL_AGE.total_seconds() // 60)} minutes old. " + data["detail"])
            result[key] = data
    return result


def read_evidence(symbols, *, as_of, since, path=None, published_through=None):
    """Time travel by both publication and actual receipt; never initialize a DB or call a service."""
    path = Path(path) if path is not None else exchange_brief.database()
    stop, start = stamp(as_of), stamp(since)
    public_stop = min(stop, stamp(published_through)) if published_through is not None else stop
    if start > stop:
        raise ValueError("Evidence start is after as-of")
    as_of = datetime.fromisoformat(stop)
    by_symbol = {s: [] for s in symbols}
    if not path.exists():
        return by_symbol, list(latest_checks(None, as_of).values())
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=5)) as db:
        db.execute("BEGIN")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='catalyst_checks'").fetchone():
            return by_symbol, list(latest_checks(None, as_of).values())
        coverage = latest_checks(db, as_of)
        if by_symbol:
            placeholders = ",".join("?" for _ in by_symbol)
            rows = db.execute(f"""
                SELECT item.data FROM catalyst_items item
                WHERE item.symbol IN ({placeholders}) AND item.published_at BETWEEN ? AND ?
                  AND item.seen_at=(SELECT MAX(version.seen_at) FROM catalyst_items version
                                    WHERE version.id=item.id AND version.seen_at<=?)
                ORDER BY item.published_at DESC, item.id
            """, (*by_symbol, start, public_stop, stop))
            for (payload,) in rows:
                item = json.loads(payload)
                by_symbol[item["symbol"]].append(item)
        return by_symbol, list(coverage.values())


if __name__ == "__main__":
    for result in capture():
        print(result["source_label"], result["status"], result["checked_at"], result["detail"])
