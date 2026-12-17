"""Foreground Kite chart viewer. Send only the current display to the owner's desk."""

from contextlib import contextmanager
from datetime import time
import json
import os
import socket
import socketserver
import stat
import sys
from threading import Event, Thread

from . import opening_moves, sector_data, universe_capture
from .kite_capture_data import DATABASE, collector_lock
from .kite_check import CheckError, interactive_authorization
from .live_scanner import assemble_snapshot
from .session_cutoff import run_collection_cli
from .workspace_activity import worker_activity

SOCKET = DATABASE.with_suffix(".session.sock")
MAX_SIZE = 8 * 1024 * 1024


class Display:
    def __init__(self):
        self.first_15 = None
        self.priors = {}
        self.body = b'{"scan":null}'

    def preview(self, opening):
        self.body = json.dumps({"scan": None, "preview": opening}, allow_nan=False).encode()

    def publish(self, path, cutoff, observed, previous, membership_seen, coverage, candidates, prices,
                receipts, actions, *, input_batches, previous_evidence, market_context, prior_levels,
                reference_batches):
        from .session_moves import enrich
        scan, _ = assemble_snapshot(cutoff, observed, previous, membership_seen, coverage, candidates, receipts,
                                    actions, input_batches, previous_evidence, market_context, prior_levels)
        self.priors.update(reference_batches)
        try:
            roster = sector_data.roster_at(path, observed)
        except opening_moves.READ_ERRORS:
            roster = None
        opening = enrich(scan, batches=input_batches, receipts=receipts, priors=self.priors,
                         roster=roster, first_15=self.first_15)
        if cutoff.time() >= time(9, 30) and self.first_15 is None:
            self.first_15 = opening["windows"]["first_15"]
        scan["session_only"] = True
        scan["message"] = "Session only. No price archive or paper scoring. " + scan["message"]
        scan["opening"] = opening
        body = json.dumps({"scan": scan}, allow_nan=False).encode()
        if len(body) > MAX_SIZE:
            raise CheckError("The current display exceeds the local size limit.")
        self.body = body
        return scan


@contextmanager
def broadcast(display, path=SOCKET):
    """Only the collector lock holder may bind. No HTTP, commands or user inputs."""
    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            self.request.settimeout(1)
            try:
                self.request.sendall(display.body)
            except OSError:
                pass

    if path.is_socket() and path.lstat().st_uid == os.getuid():
        path.unlink()
    old_mask = os.umask(0o177)
    try:
        server = socketserver.UnixStreamServer(str(path), Handler)
    finally:
        os.umask(old_mask)
    with server:
        thread = Thread(target=server.serve_forever, args=(0.1,), daemon=True)
        thread.start()
        try:
            yield
        finally:
            server.shutdown()
            thread.join(timeout=2)
            path.unlink(missing_ok=True)


def current(path=SOCKET):
    """Missing or stopped collectors have no current session."""
    try:
        mode = path.lstat()
        if not stat.S_ISSOCK(mode.st_mode) or mode.st_uid != os.getuid() or mode.st_mode & 0o077:
            return None
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(1)
            client.connect(str(path))
            with client.makefile("rb") as stream:
                data = stream.read(MAX_SIZE + 1)
        if len(data) > MAX_SIZE:
            raise ValueError("Invalid local display size.")
        return json.loads(data)
    except (FileNotFoundError, ConnectionRefusedError):
        return None


def run():
    from .catalyst_watch import watch
    today = universe_capture.now()
    first = today.replace(hour=9, minute=20, second=0, microsecond=0)
    if today.weekday() >= 5 or today.hour < 6:
        print("Start the session viewer on a weekday from 06:00 IST.")
        return 0
    with collector_lock(DATABASE), worker_activity(DATABASE, "charts", universe_capture.now) as phase:
        display = Display()
        with broadcast(display):
            phase("waiting", "Waiting for Kite sign-in. Session-only charts.")
            print("Live charts only · No Kite price archive, paper scoring or orders. Control+C stops the session.")
            auth = interactive_authorization()
            stop = Event()
            worker = Thread(target=watch, args=(stop,), daemon=True)
            worker.start()
            try:
                return universe_capture.collect_session(True, False, today, first, auth=auth, phase=phase,
                                                        publish=display.publish, preview=display.preview)
            finally:
                stop.set()
                worker.join(timeout=1)


def main():
    try:
        return run_collection_cli(run)
    except KeyboardInterrupt:
        print("Scanner stopped. The session display has been cleared.")
        return 130
    except CheckError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Scanner stopped ({type(exc).__name__}). Reopen the scanner from the desk.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
