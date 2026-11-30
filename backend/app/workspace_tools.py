"""User-initiated actions on the Mac that hosts the private research desk."""

import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from tempfile import TemporaryDirectory
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException

from .workspace_alerts import local_write
from .loader import IST
from .session_cutoff import collection_deadline


ROOT = Path(__file__).resolve().parents[2]
router = APIRouter(prefix="/api/workspace", dependencies=[Depends(local_write)])
explanation_lock = Lock()
cached_explanation = ""

# A fixed educational question is sufficient here. The model receives no live observations.
QUESTION = """Explain this stock-chart review rule to a beginner in at most 140 words.
It uses completed five-minute cash prices for stocks with listed options. The previous regular
session's low is support and its high is resistance. A close must be inside that range, approaching
the nearer level, and within one quarter of the range width. Rank by 10%-of-range proximity bands,
then an outer Bollinger Band touch (20 closes, two population standard deviations), then a
14-change simple-average RSI confirmation (at most 30 near support or at least 70 near resistance).
Break ties by exact distance and then symbol. Give one clearly hypothetical example in Indian rupees and
describe what this says about review priority. Do not give trade advice or infer option returns.
Answer in plain text using only the information in this prompt."""


@router.post("/start-scanner")
def start_scanner():
    now = datetime.now(IST)
    if now >= collection_deadline(now):
        raise HTTPException(409, detail="The scanner is closed for the day (15:30 IST).")
    if sys.platform != "darwin":
        raise HTTPException(409, detail="Run the collector command in a terminal on the host computer.")
    script = ROOT / "scripts" / "Start Chart Scanner.command"
    try:
        subprocess.run(["/usr/bin/open", "-a", "Terminal", str(script)], check=True, timeout=8,
                       capture_output=True)
    except (OSError, subprocess.SubprocessError):
        raise HTTPException(503, detail="Open Start Chart Scanner.command in the project's scripts folder.") from None
    return {"message": "Continue in the Terminal window on this Mac and complete the Kite browser sign-in."}


def find_codex():
    executable = shutil.which("codex")
    if executable:
        return executable
    architecture = {"arm64": "aarch64", "x86_64": "x86_64"}.get(platform.machine())
    extension = Path.home() / ".vscode" / "extensions"
    matches = sorted(extension.glob(f"openai.chatgpt-*/bin/macos-{architecture}/codex"),
                     key=lambda path: path.stat().st_mtime, reverse=True)
    return str(matches[0]) if matches else None


def explain_with_subscription():
    binary = find_codex()
    if not binary:
        raise HTTPException(409, detail="Install Codex on this Mac and sign in with ChatGPT to use the explanation.")
    env = {key: os.environ[key] for key in ("HOME", "PATH", "TMPDIR", "LANG") if key in os.environ}
    with TemporaryDirectory(prefix="chart-rule-") as folder:
        try:
            status = subprocess.run([binary, "login", "status"], cwd=folder, env=env, capture_output=True,
                                    text=True, timeout=8, check=False)
            if status.returncode or (status.stdout + status.stderr).strip() != "Logged in using ChatGPT":
                raise HTTPException(409, detail="Use codex login on this Mac and choose Sign in with ChatGPT.")
            output = Path(folder) / "explanation.txt"
            cmd = [binary, "-a", "never", "exec", "--ephemeral", "--ignore-user-config", "--ignore-rules",
                   "--skip-git-repo-check", "--sandbox", "read-only", "-c", 'forced_login_method="chatgpt"',
                   "-c", 'web_search="disabled"', "-c", 'model_reasoning_effort="low"']
            for feature in ("shell_tool", "unified_exec", "apps", "plugins", "hooks", "multi_agent", "multi_agent_v2"):
                cmd.extend(["--disable", feature])
            subprocess.run([*cmd, "-o", str(output), QUESTION], cwd=folder, env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90, check=True)
            answer = output.read_text().strip()
            if not answer or len(answer) > 8000:
                raise ValueError("Missing or invalid response.")
            return answer
        except (OSError, ValueError, subprocess.SubprocessError):
            raise HTTPException(503, detail="ChatGPT could not complete the explanation. Check your local Codex sign-in and plan allowance.") from None


@router.post("/explain-rule")
def explain_rule():
    global cached_explanation
    if not explanation_lock.acquire(blocking=False):
        raise HTTPException(409, detail="An explanation is already being generated.")
    try:
        if not cached_explanation:
            cached_explanation = explain_with_subscription()
        return {"explanation": cached_explanation}
    finally:
        explanation_lock.release()
