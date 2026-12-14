"""One pending local quarterly brief. The dated launch agent is the request."""

import os
import plistlib
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.parsers.expat import ExpatError

from . import exchange_brief
from .loader import IST, parse_timestamp
from .session_cutoff import collection_deadline, run_collection_cli

ROOT = Path(__file__).resolve().parents[2]
LABEL = "in.traderesearchdesk.quarterly-brief"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
DOMAIN = f"gui/{os.getuid()}" if hasattr(os, "getuid") else ""
SERVICE = f"{DOMAIN}/{LABEL}"
MODULE = "backend.app.brief_schedule"


class ScheduleError(Exception):
    """A schedule could not be safely read or changed."""


def launchctl(*args, check=True):
    return subprocess.run(["/bin/launchctl", *args], capture_output=True, text=True, check=check, timeout=10)


def mac_uses_ist():
    return Path("/etc/localtime").resolve().as_posix().endswith(("/Asia/Kolkata", "/Asia/Calcutta"))


def specification(at, include_news):
    if not mac_uses_ist():
        raise ScheduleError("Set this Mac's time zone to India Standard Time to schedule a brief.")
    logs = Path.home() / "Library" / "Logs" / "Trade Research Desk"
    logs.mkdir(mode=0o700, parents=True, exist_ok=True)
    args = [str(ROOT / ".venv/bin/python"), "-m", MODULE, at.isoformat()]
    if include_news:
        args.append("--include-news")
    return {
        "Label": LABEL, "WorkingDirectory": str(ROOT), "ProgramArguments": args,
        "EnvironmentVariables": {"TRADE_EARNINGS_DB": str(exchange_brief.database().resolve())},
        "StartCalendarInterval": {"Month": at.month, "Day": at.day, "Hour": at.hour, "Minute": at.minute},
        # Check a missed alarm on login. The guard below refuses early, expired,
        # duplicate, cancelled and replaced invocations before any network call.
        "RunAtLoad": True, "Umask": 0o077, "ProcessType": "Background",
        "StandardOutPath": str(logs / "quarterly-brief.log"),
        "StandardErrorPath": str(logs / "quarterly-brief.err"),
    }


def read_agent():
    try:
        agent = plistlib.loads(PLIST.read_bytes())
    except FileNotFoundError:
        return None
    except (ValueError, plistlib.InvalidFileException, ExpatError) as exc:
        raise ScheduleError("The brief schedule could not be read.") from exc
    if not isinstance(agent, dict) or agent.get("WorkingDirectory") != str(ROOT) or agent.get("Label") != LABEL:
        raise ScheduleError("A different workspace owns this Mac's quarterly-brief schedule.")
    return agent


def read_request():
    agent = read_agent()
    if not agent:
        return None
    args = agent.get("ProgramArguments", [])
    if (not isinstance(args, list) or len(args) not in (4, 5) or args[1:3] != ["-m", MODULE]
            or args[4:] not in ([], ["--include-news"])):
        raise ScheduleError("A legacy brief schedule is installed. Cancel it or choose a one-time run.")
    return parse_timestamp(args[3]), "--include-news" in args[4:]


def schedule_status(now):
    try:
        request = read_request()
    except (OSError, ValueError, ScheduleError):
        return dict(state="unavailable", scheduled_at=None, include_news=False,
                    message="This Mac's schedule could not be verified.")
    if request is None:
        return dict(state="off", scheduled_at=None, include_news=False, message="No automatic brief scheduled.")
    at, include_news = request
    if now >= collection_deadline(at):
        return dict(state="missed", scheduled_at=at.isoformat(), include_news=include_news,
                    message="The scheduled time passed without a run before 15:30 IST. Choose another time.")
    return dict(state="scheduled", scheduled_at=at.isoformat(), include_news=include_news,
                message="Scheduled once on this Mac." if at > now else "Waiting for the scheduled check to start.")


def pending_time(now):
    status = schedule_status(now)
    return status["scheduled_at"] if status["state"] == "scheduled" else None


def write_agent(data):
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    # Never chmod the user's existing LaunchAgents directory.
    with NamedTemporaryFile(dir=PLIST.parent, delete=False) as temp:
        name = Path(temp.name)
        try:
            temp.write(plistlib.dumps(data))
            temp.flush()
            os.fsync(temp.fileno())
            os.replace(name, PLIST)
        finally:
            name.unlink(missing_ok=True)


def schedule_lock(*, wait):
    from .earnings_release_sources import locked

    folder = exchange_brief.database().parent
    folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    return locked(folder / "brief-schedule.lock", wait=wait)


def configure(at=None, include_news=False):
    """Replace or cancel only this project's agent, restoring prior state on failure."""
    if sys.platform != "darwin":
        raise ScheduleError("One-time scheduling requires the Mac running the research desk.")
    if at is not None:
        at = at.astimezone(IST)
        if at.second or at.microsecond or at <= exchange_brief.now_ist() or at >= collection_deadline(at):
            raise ValueError("Choose a future minute before 15:30 IST on the selected date.")
    desired = specification(at, include_news) if at else None
    with schedule_lock(wait=False):
        previous = read_agent()
        loaded = launchctl("print", SERVICE, check=False)
        if not loaded.returncode:
            # The scheduled worker consumes its plist before collecting. Its
            # dormant service may still be registered until logout.
            if not previous and (str(PLIST) not in loaded.stdout or MODULE not in loaded.stdout or str(ROOT) not in loaded.stdout):
                raise ScheduleError("A different service is using the schedule name.")
            if previous == desired and desired:
                return
            launchctl("bootout", SERVICE)
        try:
            if desired:
                write_agent(desired)
                launchctl("bootstrap", DOMAIN, str(PLIST))
            else:
                PLIST.unlink(missing_ok=True)
        except (OSError, subprocess.SubprocessError):
            if previous:
                write_agent(previous)
                if not loaded.returncode:
                    launchctl("bootstrap", DOMAIN, str(PLIST))
            else:
                PLIST.unlink(missing_ok=True)
            raise


def run_due(at, include_news):
    from .brief_jobs import run_job

    if exchange_brief.now_ist() < at:
        return
    with schedule_lock(wait=True):
        now = exchange_brief.now_ist()
        if read_request() != (at, include_news) or not at <= now < collection_deadline(at):
            return
        # This file is the durable single-use permission. Removing it before
        # work prevents an annual repeat, a login replay or a crash retry.
        PLIST.unlink()
        for job in (("earnings", "news") if include_news else ("earnings",)):
            print(run_job(job), flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scheduled_at", type=parse_timestamp)
    parser.add_argument("--include-news", action="store_true")
    args = parser.parse_args()
    run_collection_cli(lambda: run_due(args.scheduled_at, args.include_news))
