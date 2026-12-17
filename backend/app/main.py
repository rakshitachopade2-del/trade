"""Local daily research workspace, blind historical replay and synthetic fixture demo."""

from contextlib import asynccontextmanager
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .workspace_alerts import router as alerts_router
from .workspace_tools import router as tools_router
from .workspace_activity import router as activity_router
from .brief_controls import router as brief_router
from .reanalysis import router as reanalysis_router
from .live_scanner import router as charts_router
from .stock_review import router as stock_review_router
from .exchange_brief import router as earnings_router
from .earnings_reaction_store import router as reactions_router
from .paper_trial import router as paper_router
from .strategy_tests import router as strategy_tests_router
from .engine import replay
from .history import router as history_router
from .strategy_store import router as strategies_router
from .ideas.routes import router as ideas_router
from .shortlist_holdout import PERIODS, REPORT_FILE
from . import methods_holdout
from .history import PRIVATE_DATA
from .loader import load_dataset, parse_timestamp

REPLAY_TIMES = [f"2026-10-30T09:{minute}:00+05:30" for minute in ("30", "35", "40")]


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Fail startup with file/row diagnostics if fixtures are invalid.
    app.state.dataset = load_dataset()
    yield


app = FastAPI(title="Trade research desk", version="0.1.0", lifespan=lifespan)


@app.middleware("http")
async def private_workspace(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/workspace/"):
        response.headers["Cache-Control"] = "no-store"
    return response


for router in (history_router, alerts_router, tools_router, charts_router, earnings_router, strategies_router, reactions_router, paper_router, activity_router, ideas_router,
               brief_router, reanalysis_router, stock_review_router, strategy_tests_router):
    app.include_router(router)


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "synthetic_demo", "orders_enabled": False}


@app.get("/api/research/shortlist-tests")
def shortlist_tests():
    """Only return saved aggregate evidence. API reads never run or rescore a trial."""
    studies, missing = [], []
    for period, (start, end) in PERIODS.items():
        try:
            report = json.loads((PRIVATE_DATA / f"shortlist-{period}" / REPORT_FILE).read_bytes())
            if (report["study"] != f"{period}-shortlist-v1" or report["evaluation_start"] != start.isoformat()
                    or report["evaluation_end"] != end.isoformat()):
                raise ValueError("Unexpected study identity.")
            study = {field: report[field] for field in ("study", "evaluation_start", "evaluation_end", "rules",
                     "blind_sha256", "protocol_sha256", "availability", "archive_revision", "sources",
                     "symbols", "price_basis_check", "primary", "cadence", "ranking")}
            study["session_count"] = len(report["days"])
            studies.append(study)
        except FileNotFoundError:
            missing.append(period)
        except (OSError, ValueError, TypeError, KeyError):
            raise HTTPException(503, detail="A saved shortlist test could not be read.") from None
    return {"studies": studies, "missing_periods": missing}


@app.get("/api/research/methods-tests")
def methods_tests():
    """Serve saved aggregate observations from the January and March comparison."""
    studies, missing = [], []
    for period, (start, end) in methods_holdout.PERIODS.items():
        try:
            path = PRIVATE_DATA / f"shortlist-{period}" / methods_holdout.REPORT_FILE
            report = json.loads(path.read_bytes())
            if (report["period"] != period or report["version"] != methods_holdout.VERSION
                    or report["evaluation_start"] != start.isoformat() or report["evaluation_end"] != end.isoformat()
                    or set(report["methods"]) != {"levels", "matched", "hourly", "opening_range"}
                    or set(report["comparisons"]) != {"matched", "hourly", "opening_range"}):
                raise ValueError("The stored report does not match the requested protocol.")
            studies.append({field: report[field] for field in (
                "period", "version", "evaluation_start", "evaluation_end", "symbols", "price_basis_check",
                "availability", "archive_revision", "sources", "protocol_sha256", "blind_sha256",
                "methods", "comparisons")})
        except FileNotFoundError:
            missing.append(period)
        except (OSError, ValueError, TypeError, KeyError):
            raise HTTPException(503, detail="A saved chart-method comparison could not be read.") from None
    return {"studies": studies, "missing_periods": missing}


@app.get("/api/demo")
def demo():
    return {"mode": "synthetic_demo", "label": "Synthetic demo data — not current market data",
            "source": "Bundled synthetic fixtures", "replay_times": REPLAY_TIMES,
            "default_as_of": REPLAY_TIMES[1]}


@app.get("/api/replay")
def replay_endpoint(as_of: str = Query(..., description="ISO8601 with timezone offset")):
    try:
        parsed = parse_timestamp(as_of, "as_of")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return replay(app.state.dataset, parsed)


# Serve only the compiled public assets. All data access goes through the API.
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@app.get("/desk", include_in_schema=False)
@app.get("/history", include_in_schema=False)
@app.get("/", include_in_schema=False)
def workspace_page():
    if not (DIST / "index.html").is_file():
        raise HTTPException(503, detail="Build the UI with npm --prefix frontend run build.")
    return FileResponse(DIST / "index.html")


@app.get("/trade-research-icon.png", include_in_schema=False)
def workspace_icon():
    return FileResponse(Path(__file__).resolve().parents[2] / "frontend/public/trade-research-icon.png")


if (DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="built-assets")
