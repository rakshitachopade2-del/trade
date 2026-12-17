"""Append-only local experiment journal.

Each write extends the caller's verified head. Keep a separate copy of the latest
digest to detect rollback to an otherwise valid prefix. Local wall time is a
record of the write attempt, not independent proof of the commitment time.
"""

from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3

from .loader import IST

_SCHEMA = (
    """CREATE TABLE events (
        seq INTEGER PRIMARY KEY, key TEXT UNIQUE NOT NULL, written_at TEXT NOT NULL,
        payload TEXT NOT NULL, digest TEXT NOT NULL)""",
    """CREATE TRIGGER no_update BEFORE UPDATE ON events
        BEGIN SELECT RAISE(ABORT, 'Append only'); END""",
    """CREATE TRIGGER no_delete BEFORE DELETE ON events
        BEGIN SELECT RAISE(ABORT, 'Append only'); END""",
    # REPLACE can bypass delete triggers when recursive triggers are disabled.
    """CREATE TRIGGER append_only BEFORE INSERT ON events
        WHEN NEW.seq != (SELECT coalesce(max(seq), 0) + 1 FROM events)
          OR EXISTS (SELECT 1 FROM events WHERE key IN (NEW.key, 'seal'))
        BEGIN SELECT RAISE(ABORT, 'Invalid append'); END""",
)


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(previous, seq, key, written_at, encoded):
    header = _json(["experiment-log-v1", previous, seq, key, written_at])
    return sha256((header + "\n" + encoded).encode()).hexdigest()


def _connect(path, mode):
    if not path.is_file():
        raise FileNotFoundError(path)
    return sqlite3.connect(path.absolute().as_uri() + "?mode=" + mode, uri=True)


def _verified(db, expected_head):
    schema = {r[0] for r in db.execute("SELECT sql FROM sqlite_master WHERE tbl_name='events' AND sql IS NOT NULL")}
    if schema != set(_SCHEMA):
        raise ValueError("Changed experiment log schema.")
    events = []
    previous = ""
    seen = set()
    for seq, key, stamp, raw, digest in db.execute("SELECT * FROM events ORDER BY seq"):
        if (seq != len(events) + 1 or not isinstance(key, str) or not key.strip()
                or key in seen or "seal" in seen or (seq == 1) != (key == "registration")
                or not isinstance(stamp, str) or not isinstance(raw, str)
                or _digest(previous, seq, key, stamp, raw) != digest):
            raise ValueError("Invalid experiment log chain.")
        payload = json.loads(raw)
        if not isinstance(payload, dict) or _json(payload) != raw:
            raise ValueError("Invalid experiment event payload.")
        events.append(dict(seq=seq, key=key, written_at=stamp, payload=payload, digest=digest))
        previous = digest
        seen.add(key)
    if not events or (expected_head is not None and expected_head != previous):
        raise ValueError("Missing events or changed experiment log head.")
    return events


def _insert(db, seq, key, payload, previous):
    if not isinstance(payload, dict):
        raise ValueError("Expected an object for the event payload.")
    raw = _json(payload)
    if _json(json.loads(raw)) != raw:
        raise ValueError("Payload must use canonical JSON keys.")
    stamp = datetime.now(IST).isoformat(timespec="microseconds")
    digest = _digest(previous, seq, key, stamp, raw)
    db.execute("INSERT INTO events VALUES (?,?,?,?,?)", (seq, key, stamp, raw, digest))
    return digest


def create(path: Path, payload: dict) -> str:
    """Create a private journal exclusively. Never open an existing log for replacement."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600))
    try:
        with closing(_connect(path, "rw")) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for statement in _SCHEMA:
                db.execute(statement)
            return _insert(db, 1, "registration", payload, "")
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def read(path: Path, *, expected_head: str | None = None) -> list[dict]:
    with closing(_connect(path, "ro")) as db, db:
        db.execute("BEGIN")
        return _verified(db, expected_head)


def append(path: Path, key: str, payload: dict, *, expected_head: str) -> str:
    """Check the chain and the caller's last digest under the same write lock."""
    if not isinstance(key, str) or not key.strip() or not isinstance(expected_head, str):
        raise ValueError("Event key and expected head are required.")
    with closing(_connect(path, "rw")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        records = _verified(db, expected_head)
        if records[-1]["key"] == "seal":
            raise ValueError("The experiment log is sealed.")
        if any(r["key"] == key for r in records):
            raise ValueError("Duplicate experiment event key.")
        return _insert(db, len(records) + 1, key, payload, expected_head)
