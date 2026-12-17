"""Engine boundary, output validation and the hard rules (plan sections 4 and 5).

The engine is one function: request dict in, JSON text out. Phase 3a uses FakeEngine only.
The hard rules run in code after the engine answers; the engine cannot relax them.
"""

import json
import math
import os
import shutil
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import time as wall_time
from pathlib import Path

from ..loader import IST

PLAYBOOK_VERSION = "playbook-v1"
PROMPT_VERSION = "ideas-prompt-v2"
PLAYBOOK = Path(__file__).with_name("playbook.md")
MAX_TOOL_CALLS, MAX_SECONDS = 8, 180
MIN_REWARD_RISK, MAX_ACTIONABLE = 2.0, 5
EARLIEST, LATEST = wall_time(9, 45), wall_time(14, 45)
RESULTS_BLOCK_SESSIONS = 2
VERDICTS, CONFIDENCE = {"long", "short", "no_trade"}, ["low", "medium", "high"]
SETUPS = {"A_no_news_fade", "B_results_drift", "C_trend_pullback"}


class EngineError(Exception):
    """The engine could not produce an answer (not signed in, timed out, refused)."""


TOOL_GUIDE = {
    "filing_text": {"symbol": "str", "id": "str (optional notice id)"},
    "peers": {"symbol": "str"},
    "daily_history": {"symbol": "str", "days": "int 1 to 60"},
    "past_similar_moves": {"symbol": "str", "min_atr": "float", "follow_sessions": "positive int"},
    "nifty_context": {},
    "idea_history": {"symbol": "str"},
}
ANSWER_GUIDE = {
    "symbol": "same as evidence", "data_cutoff": "same as evidence", "setup": "same as evidence",
    "verdict": "long | short | no_trade", "no_trade_reason": "required when verdict is no_trade",
    "entry": {"type": "limit | on_confirmation", "zone": ["low price", "high price"], "trigger": "plain English"},
    "stop": "price", "targets": ["first target price", "optional second"], "reward_risk": "number",
    "expected_move_pct": ["low", "high"], "expected_time": "e.g. 1-3 sessions", "time_stop": "plain English",
    "time_stop_sessions": "integer 1-10", "confidence": "low | medium | high",
    "reasons_for": ["..."], "reasons_against": ["..."], "invalidated_if": "plain English",
    "checks_run": ["tool names used"], "evidence_refs": ["sources from the evidence you relied on"],
}
SYSTEM_PROMPT = (
    "You review one Indian stock candidate for a research desk. The trader places every order manually; "
    "you never place or suggest placing orders through any system. Follow the playbook in the request. "
    "Use only the evidence and tool results in the request; values that are null are unknown, not favourable. "
    "Never claim a probability of profit or a win rate. no_trade is the default and must state its reason. "
    "Reply with exactly ONE JSON object and nothing else: either a tool request "
    '{"tool": <name>, "args": {...}} using these read-only tools ' + json.dumps(TOOL_GUIDE) +
    " (at most 8 in total), or the final answer with these fields: " + json.dumps(ANSWER_GUIDE) + "."
)


def strip_fences(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text.strip()


class ClaudeCodeEngine:
    """Claude Code headless under the owner's claude.ai subscription. No API key, tools, MCP servers or settings.

    The model gets no built-in tools (no shell, files or web). Research tools run in analyse(), outside the model.
    """

    name = "claude-code"

    def __init__(self, binary=None, model=None, timeout=150, run=subprocess.run):
        self.binary, self.model, self.timeout, self.run = binary, model, timeout, run

    def command(self):
        binary = self.binary or shutil.which("claude")
        if not binary:
            raise EngineError("Claude Code is not installed on this Mac.")
        cmd = [binary, "-p", "--output-format", "json", "--max-turns", "1", "--tools", "",
               "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--setting-sources", "",
               "--disable-slash-commands", "--no-session-persistence", "--system-prompt", SYSTEM_PROMPT]
        return cmd + (["--model", self.model] if self.model else [])

    def __call__(self, request):
        # The subscription login needs the user identity; an API key in the environment is never passed on.
        env = {k: os.environ[k] for k in ("HOME", "PATH", "TMPDIR", "LANG", "USER", "LOGNAME") if k in os.environ}
        with TemporaryDirectory(prefix="ideas-engine-") as folder:
            try:
                done = self.run(self.command(), input=json.dumps(request), cwd=folder, env=env, capture_output=True,
                                text=True, timeout=self.timeout, check=False)
            except (OSError, subprocess.SubprocessError) as exc:
                raise EngineError(f"Claude Code did not finish: {type(exc).__name__}.") from None
        try:
            envelope = json.loads(done.stdout)
        except (json.JSONDecodeError, TypeError):
            raise EngineError("Claude Code returned no JSON result.") from None
        if envelope.get("is_error") or not isinstance(envelope.get("result"), str):
            raise EngineError(f"Claude Code reported an error: {envelope.get('api_error') or envelope.get('result')}")
        return strip_fences(envelope["result"])


class CodexEngine:
    """Codex CLI under the owner's ChatGPT sign-in, as in workspace_tools. No shell, web, apps or plugins."""

    name = "codex"
    FEATURES_OFF = ("shell_tool", "unified_exec", "apps", "plugins", "hooks", "multi_agent", "multi_agent_v2")

    def __init__(self, binary=None, model=None, timeout=150, run=subprocess.run):
        self.binary, self.model, self.timeout, self.run = binary, model, timeout, run

    def __call__(self, request):
        from ..workspace_tools import find_codex
        binary = self.binary or find_codex()
        if not binary:
            raise EngineError("Codex is not installed on this Mac.")
        env = {k: os.environ[k] for k in ("HOME", "PATH", "TMPDIR", "LANG") if k in os.environ}
        with TemporaryDirectory(prefix="ideas-engine-") as folder:
            out = Path(folder) / "answer.txt"
            cmd = [binary, "-a", "never", "exec", "--ephemeral", "--ignore-user-config", "--ignore-rules",
                   "--skip-git-repo-check", "--sandbox", "read-only", "-c", 'forced_login_method="chatgpt"',
                   "-c", 'web_search="disabled"', "-c", 'model_reasoning_effort="medium"']
            for feature in self.FEATURES_OFF:
                cmd += ["--disable", feature]
            cmd += (["-m", self.model] if self.model else []) + ["-o", str(out), "-"]
            try:
                status = self.run([binary, "login", "status"], cwd=folder, env=env, capture_output=True, text=True,
                                  timeout=8, check=False)
                if status.returncode or (status.stdout + status.stderr).strip() != "Logged in using ChatGPT":
                    raise EngineError("Codex is not signed in with ChatGPT. Run codex login on this Mac.")
                done = self.run(cmd, input=SYSTEM_PROMPT + "\n\n" + json.dumps(request), cwd=folder, env=env,
                                capture_output=True, text=True, timeout=self.timeout, check=False)
                answer = out.read_text() if out.exists() else ""
            except (OSError, subprocess.SubprocessError) as exc:
                raise EngineError(f"Codex did not finish: {type(exc).__name__}.") from None
        if done.returncode or not answer.strip():
            raise EngineError(f"Codex returned no answer (exit {done.returncode}).")
        return strip_fences(answer)


class FakeEngine:
    """Returns fixed responses in order (the last one repeats). Records every request it receives."""

    name = "fake-engine"

    def __init__(self, *responses):
        self.responses = [r if isinstance(r, str) else json.dumps(r) for r in responses]
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        return self.responses[min(len(self.requests) - 1, len(self.responses) - 1)]


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def texts(x):
    return isinstance(x, list) and all(isinstance(i, str) for i in x)


def validate(output, pack):
    """Return a list of schema problems; empty means valid."""
    if not isinstance(output, dict):
        return ["The answer is not a JSON object."]
    errors = []
    if output.get("symbol") != pack["symbol"]:
        errors.append("symbol must match the evidence pack.")
    if output.get("data_cutoff") != pack["data_cutoff"]:
        errors.append("data_cutoff must match the evidence pack.")
    if output.get("setup") != pack["setup"] or pack["setup"] not in SETUPS:
        errors.append("setup must match the evidence pack's playbook setup.")
    verdict = output.get("verdict")
    if verdict not in VERDICTS:
        errors.append("verdict must be long, short or no_trade.")
    if output.get("confidence") not in CONFIDENCE:
        errors.append("confidence must be low, medium or high.")
    for key in ("reasons_for", "reasons_against", "checks_run", "evidence_refs"):
        if not texts(output.get(key)):
            errors.append(f"{key} must be a list of strings.")
    if verdict == "no_trade":
        if not (isinstance(output.get("no_trade_reason"), str) and output["no_trade_reason"].strip()):
            errors.append("no_trade must state no_trade_reason.")
        return errors
    entry = output.get("entry")
    if not (isinstance(entry, dict) and entry.get("type") in {"limit", "on_confirmation"}
            and isinstance(entry.get("zone"), list) and len(entry["zone"]) == 2 and all(map(number, entry["zone"]))
            and isinstance(entry.get("trigger"), str)):
        errors.append("entry needs type, a two-price zone and a trigger.")
    if not number(output.get("stop")):
        errors.append("stop must be a price.")
    if not (isinstance(output.get("targets"), list) and output["targets"] and all(map(number, output["targets"]))):
        errors.append("targets must be a non-empty list of prices.")
    if not (isinstance(output.get("time_stop_sessions"), int) and 1 <= output["time_stop_sessions"] <= 10):
        errors.append("time_stop_sessions must be 1-10.")
    if not isinstance(output.get("time_stop"), str):
        errors.append("time_stop must describe the time stop.")
    move = output.get("expected_move_pct")
    if not (isinstance(move, list) and len(move) == 2 and all(map(number, move))):
        errors.append("expected_move_pct must be [low, high].")
    if not isinstance(output.get("expected_time"), str) or not isinstance(output.get("invalidated_if"), str):
        errors.append("expected_time and invalidated_if are required.")
    return errors


def request_for(pack, tool_results, problem=None):
    return {"prompt_version": PROMPT_VERSION, "playbook_version": PLAYBOOK_VERSION,
            "playbook": PLAYBOOK.read_text(), "evidence": pack, "tool_results": tool_results,
            "previous_problem": problem}


def analyse(pack, engine, tools=None, clock=time.monotonic):
    """Run one candidate. At most 8 tool calls and 3 minutes; an invalid answer is retried once."""
    started = clock()
    calls, problem = [], None
    for attempt in range(2):
        while True:
            if clock() - started > MAX_SECONDS:
                return {"status": "analysis_failed", "output": None, "tool_calls": calls,
                        "error": "The analysis exceeded 3 minutes."}
            failure = None
            try:
                answer = json.loads(engine(request_for(pack, calls, problem)))
            except (json.JSONDecodeError, TypeError):
                answer = None
            except EngineError as exc:
                answer, failure = None, str(exc)
            if isinstance(answer, dict) and "tool" in answer and set(answer) <= {"tool", "args"}:
                if len(calls) >= MAX_TOOL_CALLS or tools is None or answer["tool"] not in tools:
                    problem = "Tool limit reached or unknown tool. Answer with the final JSON now."
                    calls.append({"tool": answer["tool"], "error": problem})
                    if len(calls) > MAX_TOOL_CALLS + 1:
                        break
                    continue
                try:
                    result = tools[answer["tool"]](**(answer.get("args") or {}))
                except (TypeError, ValueError, KeyError) as exc:
                    result = {"error": f"Tool failed: {type(exc).__name__}."}
                calls.append({"tool": answer["tool"], "args": answer.get("args") or {}, "result": result})
                continue
            break
        errors = validate(answer, pack)
        if not errors:
            return {"status": "ok", "output": answer, "tool_calls": calls, "error": None}
        problem = failure or "The previous answer was invalid: " + " ".join(errors)
    return {"status": "analysis_failed", "output": None, "tool_calls": calls, "error": problem}


def reward_risk(output):
    """Reward to the first target over risk to the stop, from the middle of the entry zone."""
    entry = sum(output["entry"]["zone"]) / 2
    risk = abs(entry - output["stop"])
    return abs(output["targets"][0] - entry) / risk if risk else 0.0


def to_no_trade(output, reason):
    return {**output, "verdict": "no_trade", "no_trade_reason": reason, "actionable": False}


def enforce(output, pack, now):
    """Apply the playbook's hard rules. Returns the stored verdict with `actionable` and `rule_notes`."""
    notes = []
    result = {**output, "actionable": False, "rule_notes": notes}
    unknown = pack.get("unknown_checks") or []
    if result["confidence"] == "high" and unknown:
        result["confidence"] = "medium"
        notes.append("Confidence capped at medium: some setup checks are unknown.")
    if result["verdict"] == "no_trade":
        return result
    low, high = sorted(result["entry"]["zone"])
    stop, target = result["stop"], result["targets"][0]
    long = result["verdict"] == "long"
    if not ((stop < low and high < target) if long else (stop > high and low > target)):
        return {**to_no_trade(result, "The stop and first target are on the wrong side of the entry zone."),
                "rule_notes": notes}
    rr = reward_risk(result)
    if result.get("reward_risk") is not None and number(result["reward_risk"]) and abs(result["reward_risk"] - rr) > 0.05:
        notes.append(f"Reward-to-risk recomputed in code: {rr:.2f} (engine said {result['reward_risk']}).")
    result["reward_risk"] = round(rr, 2)
    local = now.astimezone(IST).time()
    upcoming = pack["upcoming"]["value"] or {}
    soon = set((upcoming.get("sessions") or [])[:RESULTS_BLOCK_SESSIONS])
    ban = pack["fo_ban"]["value"]
    blockers = [
        (rr < MIN_REWARD_RISK, f"Reward-to-risk {rr:.2f} is below {MIN_REWARD_RISK:g}."),
        (not EARLIEST <= local <= LATEST, "New ideas are allowed only from 09:45 to 14:45 IST."),
        (bool(soon & set(upcoming.get("results_meetings") or [])), "A results meeting is due within 2 sessions."),
        (ban is None, "The F&O ban list could not be checked."),
        (ban is True, "The stock is in the F&O ban period."),
    ]
    for blocked, reason in blockers:
        if blocked:
            return {**to_no_trade(result, reason), "rule_notes": notes}
    if result["confidence"] == "low":
        notes.append("Low confidence: watch only.")
        return result
    result["actionable"] = True
    return result


def cap_actionable(results, already_today):
    """At most 5 actionable ideas per day, ranked by confidence and then reward-to-risk."""
    order = sorted((r for r in results if r["actionable"]),
                   key=lambda r: (-CONFIDENCE.index(r["confidence"]), -r["reward_risk"], r["symbol"]))
    room = max(0, MAX_ACTIONABLE - already_today)
    for r in order[room:]:
        r["actionable"] = False
        r["rule_notes"].append("Daily limit of 5 actionable ideas reached: watch only.")
    return results


ENGINES = {"claude-code": ClaudeCodeEngine, "codex": CodexEngine}
CLAUDE_MODELS = [("claude-opus-5-5", "Opus 5.5"), ("claude-sonnet-5-5", "Sonnet 5.5"),
                 ("claude-haiku-5-5", "Haiku 5.5"), ("claude-fable-5-2", "Fable 5.2")]
CODEX_MODELS = Path.home() / ".codex" / "models_cache.json"


def codex_models(path=None):
    """The models Codex itself lists for this ChatGPT account, read from its local cache."""
    try:
        models = json.loads(Path(path or CODEX_MODELS).read_text())["models"]
        return [(m["slug"], m["display_name"]) for m in models if m.get("visibility") == "list"]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def engine_options():
    return [{"id": "claude-code", "label": "Claude",
             "models": [{"id": i, "label": label} for i, label in CLAUDE_MODELS]},
            {"id": "codex", "label": "ChatGPT", "models": [{"id": i, "label": label} for i, label in codex_models()]}]


def make_engine(name, model=None, **options):
    """The one place an engine is chosen; every engine is called as engine(request) -> str."""
    try:
        return ENGINES[name](model=model, **options)
    except KeyError:
        raise ValueError(f"Unknown engine {name!r}. Choose one of {', '.join(sorted(ENGINES))}.") from None
