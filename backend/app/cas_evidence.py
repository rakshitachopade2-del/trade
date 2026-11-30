"""Dated closing-auction eligibility from the NSE capital-market security master."""

import csv
import fcntl
import gzip
import hashlib
import io
import json
import os
import tempfile
import zlib
from datetime import date, datetime
from pathlib import Path

from .loader import IST, parse_timestamp
from .nse_earnings import read_url

ROOT = Path(__file__).resolve().parents[2] / "private-data" / "kite" / "cas"
SOURCE = "https://nsearchives.nseindia.com/content/cm/NSE_CM_security_{:%d%m%Y}.csv.gz"
READ_ERRORS = (OSError, ValueError, TypeError, KeyError, EOFError, zlib.error, csv.Error)
LIMIT = 80 * 1024 * 1024


def _flags(blob):
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as archive:
        raw = archive.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Oversized cash security master.")
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    fields = {"SctySrs", "DelFlg", "ElgbltyNrmlMkt", "TckrSymb", "ElgbltyClsgAuctnSsn"}
    if not fields.issubset(rows.fieldnames or []):
        raise ValueError("Required cash security master fields are unavailable.")
    flags = {}
    for row in rows:
        if (row["SctySrs"], row["DelFlg"], row["ElgbltyNrmlMkt"]) != ("EQ", "N", "1"):
            continue
        symbol = (row["TckrSymb"] or "").strip()
        if not symbol or symbol in flags:
            raise ValueError("Missing or duplicate active NSE EQ symbol.")
        flags[symbol] = row["ElgbltyClsgAuctnSsn"]
    if not flags:
        raise ValueError("No active NSE EQ rows in the security master.")
    return ({s for s, flag in flags.items() if flag == "1"}, {s for s, flag in flags.items() if flag == "0"})


def _paths(day, root):
    url = SOURCE.format(day)
    raw = root / day.isoformat() / url.rsplit("/", 1)[-1]
    return url, raw, raw.with_name(raw.name + ".receipt.json")


def _read(day, as_of, root):
    url, raw, receipt = _paths(day, root)
    rec = json.loads(receipt.read_bytes())
    seen = parse_timestamp(rec["observed_at"])
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("An offset-aware observation time is required.")
    if seen > as_of:
        return None
    if (rec["url"], rec["file"], rec["date"]) != (url, raw.name, day.isoformat()):
        raise ValueError("Cash master receipt does not match the requested date or source.")
    blob = raw.read_bytes()
    digest = hashlib.sha256(blob).hexdigest()
    if digest != rec["sha256"]:
        raise ValueError("Cash master digest mismatch.")
    members, ineligible = _flags(blob)
    return {"trade_date": day.isoformat(), "kind": "cash_security_master", "source_url": url,
            "source_sha256": digest, "observed_at": seen.isoformat(), "members": members,
            "ineligible_members": ineligible}


def prior_cas_evidence(day: date, as_of: datetime, *, root=None):
    """Return only a validated master already captured by as_of. This read is offline."""
    try:
        return _read(day, as_of, ROOT if root is None else Path(root))
    except READ_ERRORS:
        return None


def prior_cas_members(day: date, as_of: datetime):
    evidence = prior_cas_evidence(day, as_of)
    return (evidence["members"], evidence["source_url"]) if evidence else (set(), "")


def _write(path, payload):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temporary = Path(f.name)
        try:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def capture_cas_master(day: date, *, root=None, fetch=read_url, clock=lambda: datetime.now(IST)):
    """Cache the original dated NSE report once. Reject a corrupt existing receipt."""
    root = ROOT if root is None else Path(root)
    url, raw, receipt = _paths(day, root)
    root.mkdir(mode=0o700, exist_ok=True, parents=True)
    raw.parent.mkdir(mode=0o700, exist_ok=True)
    if day > clock().date():
        raise ValueError("Cannot collect a future trade date.")
    with (raw.parent / "capture.lock").open("a") as lock:
        os.fchmod(lock.fileno(), 0o600)
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        if not receipt.exists():
            blob = fetch(url)
            _flags(blob)
            seen = clock()
            reference = {"url": url, "sha256": hashlib.sha256(blob).hexdigest(), "file": raw.name,
                         "date": day.isoformat(), "observed_at": seen.isoformat()}
            _write(raw, blob)
            _write(receipt, (json.dumps(reference, indent=2) + "\n").encode())
        evidence = _read(day, clock(), root)
        if evidence is None:
            raise ValueError("The saved master is dated after the observation clock.")
        return evidence
