"""Capture original NSE earnings filings used in the fixed historical pilot."""

import argparse
import csv
import fcntl
import hashlib
import json
import os
import tempfile
from calendar import monthrange
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from .nse_earnings import exchange_time

ROOT = Path(__file__).resolve().parents[2] / "private-data" / "earnings-reaction"
SYMBOLS = ("HDFCBANK", "INFY", "TCS")
ARCHIVE = "https://www.nseindia.in/api/corporate-announcements"
HOSTS = {"www.nseindia.in", "nsearchives.nseindia.in", "nsearchives.nseindia.com", "archives.nseindia.com"}
LIMIT = 32 * 1024 * 1024


def private_dir(path):
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    path.chmod(0o700)


@contextmanager
def locked(path, *, wait=True):
    with path.open("a+b") as lock:
        os.fchmod(lock.fileno(), 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def atomic_write(path, content):
    private_dir(path.parent)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        try:
            temp.write(content)
            temp.flush()
            os.fsync(temp.fileno())
        except BaseException:
            os.unlink(temp.name)
            raise
    os.replace(temp.name, path)


def save_json(path, contents):
    atomic_write(path, (json.dumps(contents, indent=2, ensure_ascii=False) + "\n").encode())


def download(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc not in HOSTS:
        raise ValueError("Expected an official NSE source")
    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"}), timeout=30) as response:
        if urlsplit(response.geturl()).netloc not in HOSTS:
            raise ValueError("Unexpected archive destination")
        content = response.read(LIMIT + 1)
    if len(content) > LIMIT:
        raise ValueError("NSE document exceeded size limit")
    return content


class FilingCache:
    def __init__(self, root, *, refresh=False, fetch=download):
        self.root = root
        private_dir(root)
        private_dir(root / "blobs")
        private_dir(root / "requests")
        self.refresh = refresh
        self.fetch = fetch
        self.requests = 0

    def get(self, url, kind):
        # Serialize version updates across simultaneous CLI captures.
        with locked(self.root / ".lock"):
            return self._get(url, kind)

    def _get(self, url, kind):
        key = hashlib.sha256(url.encode()).hexdigest()
        index = self.root / "requests" / (key + ".json")
        versions = json.loads(index.read_text()) if index.exists() else []
        if self.refresh or not versions:
            self.requests += 1
            content = self.fetch(url)
            if kind == "json" and not isinstance(json.loads(content), list):
                raise ValueError("Expected a list of NSE announcements")
            if kind == "pdf" and not content.startswith(b"%PDF-"):
                raise ValueError("Invalid NSE PDF")
            digest = hashlib.sha256(content).hexdigest()
            if not versions or digest != versions[-1]["sha256"]:
                observed = datetime.now(timezone.utc).isoformat(timespec="seconds")
                path = Path("blobs") / (digest + "." + kind)
                atomic_write(self.root / path, content)
                versions.append(dict(url=url, observed_at=observed, sha256=digest, path=str(path)))
                save_json(index, versions)
        current = versions[-1]
        content = (self.root / current["path"]).read_bytes()
        if hashlib.sha256(content).hexdigest() != current["sha256"]:
            raise ValueError("Corrupt source cache for " + url)
        return current, content


def announcements(cache, symbol, start, end):
    url = ARCHIVE + "?" + urlencode({"index": "equities", "symbol": symbol,
                                      "from_date": start.strftime("%d-%m-%Y"), "to_date": end.strftime("%d-%m-%Y")})
    source, body = cache.get(url, "json")
    rows = json.loads(body)
    if any(row["symbol"] != symbol or not start <= exchange_time(row["an_dt"]).date() <= end for row in rows):
        raise ValueError(f"Unexpected rows returned for {symbol}, {start} to {end}")
    return source, rows


CATALOG = Path(__file__).with_name("earnings_release_pilot.csv")
VERSION = "nse-reviewed-earnings-release-v1"
PROFIT = "Profit attributable to owners of the parent"
# The archive's first Jan 2025 Infosys result row has an inaccessible PDF.
# Anchor to the earliest inspectable document and keep the earlier notice visible.
EARLIER_NOTICE = {"106115810": "NSE result row 168321 at 2025-01-16 15:55:31 IST has an unavailable attachment."}


def filing_slots(payload):
    """Keep unverified filings visible in the fixed cohort without assigning a release time."""
    missing = [{**row, "released_at": None, "fundamentals": []} for row in payload.get("excluded", [])]
    return payload["events"] + missing


def capture(root=ROOT, *, refresh=False):
    private_dir(root)
    with locked(root / ".release-capture.lock"):
        return capture_locked(root, refresh)


def capture_locked(root, refresh):
    cache = FilingCache(root / "filing-source", refresh=refresh)
    with CATALOG.open() as catalog_file:
        catalog = list(csv.DictReader(catalog_file))
    review_path = root / "reviewed-fundamentals.json"
    reviewed = json.loads(review_path.read_text()) if review_path.exists() else {}
    events = []
    excluded = []
    for entry in catalog:
        symbol = entry["symbol"]
        period = date.fromisoformat(entry["period_end"])
        start = period + timedelta(days=1)
        end = date(start.year, start.month + 2, monthrange(start.year, start.month + 2)[1])
        archive, rows = announcements(cache, symbol, start, end)
        matches = [row for row in rows if str(row["seq_id"]) == entry["filing_id"]]
        context = {"symbol": symbol, "period_end": period.isoformat(), "filing_id": entry["filing_id"]}
        if len(matches) != 1 or not matches[0]["exchdisstime"]:
            excluded.append({**context, "reason": "Reviewed filing or exchange dissemination time unavailable."})
            continue
        row = matches[0]
        released = exchange_time(row["exchdisstime"]).isoformat()
        doc, _ = cache.get(row["attchmntFile"], "pdf")
        if released != entry["released_at"] or doc["sha256"] != entry["source_sha256"]:
            excluded.append({**context, "reason": "Source changed since document review. Review before use."})
            continue
        release = {**context, "released_at": released,
                   "source": "NSE corporate announcements / issuer's original results filing",
                   "source_url": doc["url"], "source_sha256": doc["sha256"], "observed_at": doc["observed_at"],
                   "source_path": "filing-source/" + doc["path"], "archive_url": archive["url"],
                   "archive_sha256": archive["sha256"], "archive_path": "filing-source/" + archive["path"],
                   "archive_observed_at": archive["observed_at"], "filing_subject": row["desc"],
                   "verification_note": EARLIER_NOTICE.get(entry["filing_id"]),
                   "fundamentals": []}
        fact = reviewed.get(doc["sha256"])
        if fact is not None:
            normalized = json.dumps(fact, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
            if hashlib.sha256(normalized).hexdigest() != entry["fact_sha256"]:
                raise ValueError(f"Reviewed fundamental record changed for {symbol} {period}.")
            # Both columns refer to three-month periods in this exact public document.
            release["fundamentals"].append({"metric": PROFIT, "unit": "INR crore", "scope": "Consolidated",
                                            "value": fact["value"], "prior_year_value": fact["prior_year_value"],
                                            "source_page": fact["source_page"], "source_line": fact["source_line"],
                                            "comparison_caution": fact["comparison_caution"],
                                            "caution_source_page": fact["caution_source_page"],
                                            "period_end": period.isoformat(),
                                            "prior_year_period_end": period.replace(year=period.year - 1).isoformat(),
                                            "available_at": released, "source_url": doc["url"],
                                            "source_sha256": doc["sha256"]})
        events.append(release)
    payload = {"version": VERSION, "start": "2024-04-01", "end": "2026-03-31", "symbols": list(SYMBOLS),
               "timestamp_basis": "Earliest verified result-containing PDF in the issuer's NSE announcement archive.",
               "events": events, "excluded": excluded}
    contents = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode()
    snapshot = root / "release-manifests" / (hashlib.sha256(contents).hexdigest() + ".json")
    if not snapshot.exists():
        atomic_write(snapshot, contents)
    atomic_write(root / "releases.json", contents)
    return payload, cache.requests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--refresh", action="store_true", help="Check original URLs again and retain changed bytes.")
    args = parser.parse_args()
    payload, requests = capture(args.root, refresh=args.refresh)
    print(f"{len(payload['events'])} verified releases, {len(payload['excluded'])} excluded, "
          f"{sum(len(row['fundamentals']) for row in payload['events'])} verified facts, {requests} HTTP requests.")


if __name__ == "__main__":
    main()
