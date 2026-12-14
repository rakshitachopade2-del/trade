"""Loopback-only controls for public quarterly and news research."""

import json
import subprocess
import sys

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StrictBool

from . import brief_schedule, exchange_brief
from .loader import parse_timestamp
from .session_cutoff import collection_deadline
from .workspace_alerts import local_write

router = APIRouter(prefix="/api/workspace")


class ScheduleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scheduled_at: str
    include_news: StrictBool = False


@router.get("/brief-schedule")
def read_schedule():
    return brief_schedule.schedule_status(exchange_brief.now_ist())


def change_schedule(body=None):
    try:
        if body is None:
            brief_schedule.configure()
        else:
            brief_schedule.configure(parse_timestamp(body.scheduled_at, "scheduled_at"), body.include_news)
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    except BlockingIOError:
        raise HTTPException(409, detail="A scheduled check is already in progress.") from None
    except brief_schedule.ScheduleError as exc:
        raise HTTPException(409, detail=str(exc)) from None
    except (OSError, subprocess.SubprocessError):
        raise HTTPException(503, detail="This Mac could not save the schedule. Check the schedule and try again.") from None
    return read_schedule()


@router.put("/brief-schedule", dependencies=[Depends(local_write)])
def set_schedule(body: ScheduleRequest):
    return change_schedule(body)


@router.delete("/brief-schedule", dependencies=[Depends(local_write)])
def cancel_schedule():
    return change_schedule()


def reanalyze(job):
    now = exchange_brief.now_ist()
    seconds_left = (collection_deadline(now) - now).total_seconds()
    if seconds_left <= 0:
        raise HTTPException(409, detail="Collection has closed for today at 15:30 IST.")
    # The CLI places a hard stop on blocked network I/O. Its timer must never
    # run inside the web server, where it could interrupt unrelated requests.
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "backend.app.brief_jobs", job],
            cwd=brief_schedule.ROOT, text=True, capture_output=True,
            stdin=subprocess.DEVNULL, check=True, timeout=seconds_left + 1,
        )
        result = json.loads(proc.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        if exchange_brief.now_ist() >= collection_deadline(now):
            raise HTTPException(409, detail="Collection stopped at the 15:30 IST cutoff.") from None
        raise HTTPException(503, detail="The check could not finish. Check activity and try again.") from None
    if result["state"] == "busy":
        raise HTTPException(409, detail=result["message"])
    return result


@router.post("/reanalyze/earnings", dependencies=[Depends(local_write)])
def reanalyze_earnings():
    return reanalyze("earnings")


@router.post("/reanalyze/news", dependencies=[Depends(local_write)])
def reanalyze_news():
    return reanalyze("news")
