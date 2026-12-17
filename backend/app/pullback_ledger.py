"""Durable offline record for the synthetic opening pullback study. No broker adapter."""

import argparse
from dataclasses import asdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import sqlite3

from . import experiment_log as log, pullback_demo as demo, pullback_evaluation as study
from . import loader, models, relative_moves, sector_pullback as rule
from .loader import IST, parse_timestamp
from .models import Bar, Eligibility, Instrument

VERSION = "synthetic-pullback-ledger-v1"
DATABASE = Path(__file__).resolve().parents[2] / "private-data" / "strategies" / (VERSION + ".sqlite3")
DEMO_CASE = "Positive average with uneven weeks"


def _json_value(obj):
    if isinstance(obj, datetime):
        if obj.utcoffset() is None:
            raise ValueError("A timezone is required.")
        return obj.astimezone(IST).isoformat()
    if isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, Decimal) and obj.is_finite():
        return str(obj)
    if isinstance(obj, frozenset):
        return sorted(obj)
    raise TypeError("Invalid experiment value.")


def _encode(obj):
    return json.dumps(obj, default=_json_value, allow_nan=False, sort_keys=True, separators=(",", ":"))


def _protocol():
    # Pin code as well as labels. An edited rule under the same name cannot reuse a run.
    files = [Path(m.__file__) for m in (rule, study, relative_moves, demo, loader, models, log)] + [Path(__file__)]
    return dict(version=VERSION, selector=rule.VERSION, evaluator=study.VERSION,
                slots=study.SLOTS, costs_bp=[10, 5], primary=list(study.PRIMARY),
                minimum_complete=study.MIN_COMPLETE, minimum_selective=study.MIN_SELECTIVE,
                week_draws=study.DRAWS, seed=study.SEED,
                sources={path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in files})


def _registration(sessions, registered_at, exercise):
    if exercise not in (DEMO_CASE, "custom synthetic test"):
        raise ValueError("Unknown synthetic exercise.")
    study.assess(sessions, (), registered_at=registered_at, as_of=registered_at, calendar_source=demo.SOURCE)
    return json.loads(_encode(dict(mode="synthetic", source=demo.SOURCE, registered_at=registered_at,
                                   sessions=sessions, exercise=exercise, protocol=_protocol())))


def _bar(row):
    return Bar(**{**row, **{k: parse_timestamp(row[k]) for k in ("bar_start", "bar_end", "available_at")}})


def _snapshot(row):
    stocks = []
    for data in row["stocks"]:
        info, listing = data["instrument"], data["listing"]
        inst = Instrument(**{**info, "available_at": parse_timestamp(info["available_at"])})
        member = Eligibility(**{**listing, **{k: parse_timestamp(listing[k]) if listing[k] is not None else None
                                            for k in ("available_at", "effective_from", "effective_to")}})
        stocks.append(rule.Stock(inst, member, tuple(map(_bar, data["bars"]))))
    return rule.Snapshot(parse_timestamp(row["as_of"]), tuple(stocks), parse_timestamp(row["actions_at"]),
                         row["actions_source"], frozenset(row["ex_dates"]))


def _check_source(snapshot):
    sources = {snapshot.actions_source}
    for stock in snapshot.stocks:
        sources.update((stock.instrument.source, stock.listing.source))
        sources.update(b.source for b in stock.bars)
    if sources != {demo.SOURCE}:
        raise ValueError("This record accepts only the synthetic exercise.")


def receipt_path(path):
    return path.with_suffix(".receipt.json")


def _demo_bars(day, index):
    moves = next(m for label, m, _ in demo.SCENARIOS if label == DEMO_CASE)
    return tuple(demo._outcomes(day, moves[index]))


def _exercise_input(action, day, index):
    if action == "score":
        return _demo_bars(day, index)
    return demo._snapshot(day, 2 if action == "select" else 3)


class Ledger:
    """One registered calendar per file. Replay saved inputs before resuming or reporting."""

    def __init__(self, path, registration, head):
        self.path = path
        self.sessions = tuple(map(date.fromisoformat, registration["sessions"]))
        self.registered_at = parse_timestamp(registration["registered_at"])
        self.exercise = registration["exercise"]
        self.protocol = registration["protocol"]
        self.head = head
        self.count = 1
        self.index = 0
        self.as_of = self.registered_at
        self.first = self.decision = self.report = None
        self.scores = []

    @classmethod
    def create(cls, path, sessions, *, registered_at, exercise="custom synthetic test"):
        if receipt_path(path).exists():
            raise FileExistsError("A receipt already exists for this study.")
        registration = _registration(sessions, registered_at, exercise)
        return cls(path, registration, log.create(path, registration))

    @classmethod
    def load(cls, path, *, expected_head=None):
        events = log.read(path, expected_head=expected_head)
        first = events[0]
        payload = first["payload"]
        book = cls(path, payload, first["digest"])
        expected = _registration(book.sessions, book.registered_at, book.exercise)
        if first["key"] != "registration" or _encode(payload) != _encode(expected):
            raise ValueError("The saved protocol or source files differ from this study.")
        for event in events[1:]:
            key, data = event["key"], event["payload"]
            action = key.split("/")[-1]
            if action in ("select", "confirm"):
                arg = _snapshot(data["snapshot"])
            elif action == "score":
                arg = tuple(map(_bar, data["observed"]))
            else:
                arg = data.get("reason")
            book._step(action, parse_timestamp(data["as_of"]), arg, replay=event)
        receipt = receipt_path(path)
        if book.report is not None or receipt.exists():
            if (book.report is None or not receipt.is_file()
                    or receipt.read_text(encoding="utf-8") != book._receipt()):
                raise ValueError("The separate final receipt is missing or inconsistent.")
        return book

    @property
    def next_action(self):
        if self.report is not None:
            return "sealed"
        if self.index == len(self.sessions):
            return "seal"
        if self.decision is not None:
            return "score"
        return "confirm" if self.first is not None else "select"

    def select(self, snapshot):
        self._step("select", snapshot.as_of, snapshot)

    def confirm(self, snapshot):
        self._step("confirm", snapshot.as_of, snapshot)

    def score(self, bars, *, as_of):
        self._step("score", as_of, tuple(bars))

    def miss(self, reason, *, as_of):
        """Close a missed selection or confirmation. Reviewed days must use score()."""
        self._step("miss", as_of, reason)

    def seal(self, *, as_of):
        self._step("seal", as_of, None)
        with os.fdopen(os.open(receipt_path(self.path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            f.write(self._receipt())
            f.flush()
            os.fsync(f.fileno())

    def _receipt(self):
        return _encode(dict(mode="synthetic", version=VERSION, head=self.head, events=self.count)) + "\n"

    def _step(self, action, stamp, arg, *, replay=None):
        expected = self.next_action
        if expected == "sealed" or (action != expected and not (action == "miss" and expected in ("select", "confirm"))):
            raise ValueError(f"Expected {expected}, received {action}.")
        if stamp.utcoffset() is None or stamp < self.as_of:
            raise ValueError("Missing timezone or backward study clock.")
        stamp = stamp.astimezone(IST)
        if action != "seal" and stamp.date() != self.sessions[self.index]:
            raise ValueError("Wrong session for the registered calendar.")
        if self.exercise == DEMO_CASE and action != "seal":
            # The repeatable CLI exercise cannot be resumed with a different price path.
            if action == "miss" or arg != _exercise_input(action, stamp.date(), self.index):
                raise ValueError("Data differ from the registered synthetic exercise.")
        key = "seal" if action == "seal" else f"{stamp.date()}/{action}"
        payload = dict(mode="synthetic", as_of=stamp)
        if action in ("select", "confirm"):
            _check_source(arg)
            if arg.as_of != stamp:
                raise ValueError("Snapshot does not match the event time.")
            payload.update(snapshot=asdict(arg))
            if action == "select":
                result = rule.freeze(arg)
                payload.update(picks=[asdict(p) for p in result.picks], comparable=result.comparable_stocks)
            else:
                result = rule.review(self.first, arg)
                payload.update(gaps_pp=result.gaps_pp, confirmed=result.confirmed)
        elif action == "score":
            if any(b.source != demo.SOURCE for b in arg):
                raise ValueError("Unexpected outcome source.")
            if not time(10, 5) <= stamp.time() <= time(10, 10):
                raise ValueError("Score the outcome from 10:05 through 10:10 IST.")
            result = study.score_day(self.decision, arg, as_of=stamp)
            if result.status == "pending":
                raise ValueError("Incomplete outcome before the 10:10 deadline.")
            payload.update(observed=[asdict(b) for b in result.observed], status=result.status,
                           missing=result.missing, reversals=result.reversals)
        elif action == "miss":
            if stamp.time() < time(10, 10) or arg not in ("outage", "missing_evidence", "late_snapshot"):
                raise ValueError("Missing sessions require an elapsed deadline and a known reason.")
            payload.update(reason=arg)
        else:
            result = study.assess(self.sessions, self.scores, registered_at=self.registered_at,
                                  as_of=stamp, calendar_source=demo.SOURCE)
            result["mode"] = "synthetic"
            if result["pending"]:
                raise ValueError("The study has pending days.")
            payload.update(report=result)

        # The transaction must succeed before advancing the caller's in-memory state.
        if replay is None:
            if self.protocol != _protocol():
                raise ValueError("The study protocol changed after registration.")
            head = log.append(self.path, key, json.loads(_encode(payload)), expected_head=self.head)
        else:
            if key != replay["key"] or _encode(payload) != _encode(replay["payload"]):
                raise ValueError("Saved experiment disagrees with the recomputed event.")
            head = replay["digest"]
        self.head, self.as_of = head, stamp
        self.count += 1
        if action == "select":
            self.first = result
        elif action == "confirm":
            self.decision = result
        elif action == "seal":
            self.report = result
        else:
            if action == "score":
                self.scores.append(result)
            self.first = self.decision = None
            self.index += 1


def run_demo(path=DATABASE):
    """Continue the same fictional exercise, stopping at a single terminal seal."""
    registration = datetime.combine(demo.FIRST - timedelta(days=1), time(8), IST)
    if path.exists():
        book = Ledger.load(path)
        if book.exercise != DEMO_CASE or book.registered_at != registration or book.sessions != demo.SESSIONS:
            raise ValueError("This is a different synthetic study.")
    else:
        book = Ledger.create(path, demo.SESSIONS, registered_at=registration, exercise=DEMO_CASE)
    # Fixed uneven-week software check. Outcomes enter only after confirmation was committed.
    while book.index < len(book.sessions):
        day = book.sessions[book.index]
        if book.next_action == "select":
            book.select(demo._snapshot(day, 2))
        if book.next_action == "confirm":
            book.confirm(demo._snapshot(day, 3))
        book.score(_demo_bars(day, book.index), as_of=datetime.combine(day, time(10, 6), IST))
    if book.next_action == "seal":
        book.seal(as_of=book.as_of)
    return Ledger.load(path, expected_head=book.head)


def main():
    parser = argparse.ArgumentParser(description="SYNTHETIC pullback record. Offline software checks only.")
    parser.add_argument("action", choices=("demo", "verify"))
    parser.add_argument("--expected-head", help="Check the final SHA-256 from a separate copy of the receipt.")
    parser.add_argument("--session", type=date.fromisoformat, help="Inspect one fictional date (YYYY-MM-DD).")
    args = parser.parse_args()
    if args.action == "demo" and args.expected_head:
        parser.error("Use verify to check a previously recorded digest.")
    try:
        book = run_demo() if args.action == "demo" else Ledger.load(DATABASE, expected_head=args.expected_head)
        events = log.read(DATABASE, expected_head=book.head)
        print("SYNTHETIC exercise only · No market evidence")
        print(f"{book.count} entries checked · {book.index} of {len(book.sessions)} sessions closed · {book.next_action}")
        print(f"Local writes · {events[0]['written_at']} to {events[-1]['written_at']}")
        if book.report is not None:
            print(f"Exercise result · {book.report['status']} · {book.report['complete']} complete"
                  f" · {book.report['selective']} selective")
        print("SHA-256 ·", book.head)
        if args.session:
            if args.session not in book.sessions:
                raise ValueError("Date outside the synthetic calendar.")
            for event in events:
                if not event["key"].startswith(args.session.isoformat() + "/"):
                    continue
                data = event["payload"]
                action = event["key"].split("/")[-1]
                if action == "select":
                    detail = "ranked " + ", ".join(p["symbol"] for p in data["picks"])
                elif action == "confirm":
                    detail = "kept " + (", ".join(data["confirmed"]) or "none")
                else:
                    detail = data.get("status") or data["reason"]
                print(f"SYNTHETIC · {data['as_of']} · {action} · {detail} · written {event['written_at']}")
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Synthetic study could not be verified. {exc}\n")


if __name__ == "__main__":
    main()
