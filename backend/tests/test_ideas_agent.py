import json
import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.app.ideas import agent
from backend.app.ideas.tools import make_tools
from backend.tests.ideas_fixtures import at

CUTOFF = at(11, 0)


class HistoryToolTests(unittest.TestCase):
    def test_synthetic_history_requests_cannot_bypass_row_limit_or_look_backwards(self):
        history = [{"date": CUTOFF.date(), "index": i} for i in range(120)]
        tools = make_tools(scan={}, daily_bars={"AAA": history}, notices=[], cutoff=CUTOFF)
        daily = tools["daily_history"]
        self.assertEqual(len(daily("AAA")["bars"]), 20)
        self.assertEqual(daily("AAA", 60)["bars"][0]["index"], 60)
        for days in (0, -1, False, True, 0.1, "0", 61):
            with self.assertRaises(ValueError):
                daily("AAA", days)
        for interval in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                tools["past_similar_moves"]("AAA", follow_sessions=interval)


def pack(symbol="AAA", unknown=(), meetings=(), ban=False, sessions=("2026-12-07", "2026-12-08", "2026-12-09")):
    return {"symbol": symbol, "setup": "C_trend_pullback", "data_cutoff": CUTOFF.isoformat(),
            "unknown_checks": list(unknown),
            "upcoming": {"value": {"results_meetings": list(meetings), "ex_dates": [], "sessions": list(sessions)}},
            "fo_ban": {"value": ban}}


def idea(symbol="AAA", verdict="long", confidence="medium", zone=(100.0, 101.0), stop=98.0, targets=(106.5,), **extra):
    base = {"symbol": symbol, "data_cutoff": CUTOFF.isoformat(), "setup": "C_trend_pullback", "verdict": verdict,
            "entry": {"type": "limit", "zone": list(zone), "trigger": "Holds the level."}, "stop": stop,
            "targets": list(targets), "reward_risk": 2.4, "expected_move_pct": [1.0, 2.0],
            "expected_time": "1-2 sessions", "time_stop": "close of day 2", "time_stop_sessions": 2,
            "confidence": confidence, "reasons_for": ["a", "b", "c"], "reasons_against": ["x", "y"],
            "invalidated_if": "Closes below 98.", "checks_run": [], "evidence_refs": []}
    return {**base, **extra}


NO_TRADE = {"symbol": "AAA", "data_cutoff": CUTOFF.isoformat(), "setup": "C_trend_pullback", "verdict": "no_trade",
            "no_trade_reason": "Trend unclear.", "confidence": "low", "reasons_for": [], "reasons_against": ["x"],
            "checks_run": [], "evidence_refs": []}


class FakeClock:
    def __init__(self, step=0.0):
        self.t, self.step = 0.0, step

    def __call__(self):
        self.t += self.step
        return self.t


class AnalyseTest(unittest.TestCase):
    def test_valid_answer_and_playbook_reach_the_engine(self):
        engine = agent.FakeEngine(idea())
        result = agent.analyse(pack(), engine, clock=FakeClock())
        self.assertEqual(result["status"], "ok")
        request = engine.requests[0]
        self.assertEqual(request["playbook_version"], "playbook-v1")
        self.assertIn("Setup A: fade an extreme move", request["playbook"])
        self.assertEqual(request["evidence"]["symbol"], "AAA")

    def test_invalid_answer_is_retried_once_then_fails(self):
        engine = agent.FakeEngine("not json", idea())
        self.assertEqual(agent.analyse(pack(), engine, clock=FakeClock())["status"], "ok")
        self.assertIn("invalid", engine.requests[1]["previous_problem"])
        engine = agent.FakeEngine({**idea(), "symbol": "OTHER"})
        result = agent.analyse(pack(), engine, clock=FakeClock())
        self.assertEqual((result["status"], len(engine.requests)), ("analysis_failed", 2))
        self.assertIn("symbol must match", result["error"])

    def test_no_trade_must_state_a_reason(self):
        self.assertEqual(agent.validate(NO_TRADE, pack()), [])
        self.assertIn("no_trade must state no_trade_reason.", agent.validate({**NO_TRADE, "no_trade_reason": ""}, pack()))

    def test_tools_are_limited_to_eight_calls(self):
        calls = []
        tools = {"peers": lambda symbol: calls.append(symbol) or {"moves": []}}
        engine = agent.FakeEngine(*([{"tool": "peers", "args": {"symbol": "AAA"}}] * 12), idea())
        result = agent.analyse(pack(), engine, tools, clock=FakeClock())
        self.assertEqual(len(calls), agent.MAX_TOOL_CALLS)
        self.assertEqual(result["status"], "analysis_failed")  # It kept asking for tools instead of answering.

    def test_tool_result_is_passed_back_then_answer_accepted(self):
        engine = agent.FakeEngine({"tool": "peers", "args": {"symbol": "AAA"}}, idea())
        result = agent.analyse(pack(), engine, {"peers": lambda symbol: {"moves": [1]}}, clock=FakeClock())
        self.assertEqual(result["status"], "ok")
        self.assertEqual(engine.requests[1]["tool_results"][0]["result"], {"moves": [1]})

    def test_three_minute_budget(self):
        engine = agent.FakeEngine({"tool": "peers", "args": {"symbol": "AAA"}})
        result = agent.analyse(pack(), engine, {"peers": lambda symbol: {}}, clock=FakeClock(step=100))
        self.assertEqual(result["status"], "analysis_failed")
        self.assertIn("3 minutes", result["error"])


class Done:
    def __init__(self, stdout):
        self.stdout = stdout


class FakeRun:
    """Stands in for subprocess.run: records the command and replies with a Claude Code JSON envelope."""

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def __call__(self, cmd, **kwargs):
        self.calls.append((cmd, kwargs))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return Done(reply if isinstance(reply, str) else json.dumps(reply))


def envelope(answer, is_error=False):
    return {"type": "result", "is_error": is_error, "result": answer if isinstance(answer, str) else json.dumps(answer)}


class ClaudeCodeEngineTest(unittest.TestCase):
    def engine(self, *replies):
        run = FakeRun(*replies)
        return agent.ClaudeCodeEngine(binary="/usr/bin/claude-test", run=run), run

    def test_command_has_no_tools_mcp_settings_or_api_key(self):
        engine, run = self.engine(envelope("```json\n" + json.dumps(idea()) + "\n```"))
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "secret", "USER": "me"}):
            result = agent.analyse(pack(), engine, clock=FakeClock())
        self.assertEqual(result["status"], "ok")  # Code fences are stripped.
        cmd, kwargs = run.calls[0]
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")
        self.assertEqual(cmd[cmd.index("--mcp-config") + 1], '{"mcpServers":{}}')
        self.assertEqual(cmd[cmd.index("--max-turns") + 1], "1")
        self.assertIn("--strict-mcp-config", cmd)
        self.assertNotIn("--dangerously-skip-permissions", cmd)
        self.assertNotIn("ANTHROPIC_API_KEY", kwargs["env"])
        self.assertEqual(kwargs["env"]["USER"], "me")
        self.assertEqual(json.loads(kwargs["input"])["evidence"]["symbol"], "AAA")

    def test_engine_errors_are_retried_once_then_fail(self):
        engine, run = self.engine(envelope("Not logged in", is_error=True), envelope(idea()))
        self.assertEqual(agent.analyse(pack(), engine, clock=FakeClock())["status"], "ok")
        engine, run = self.engine(subprocess.TimeoutExpired("claude", 1), "not json")
        result = agent.analyse(pack(), engine, clock=FakeClock())
        self.assertEqual((result["status"], len(run.calls)), ("analysis_failed", 2))
        self.assertIn("no JSON result", result["error"])

    def test_engine_and_model_are_chosen_by_name(self):
        engine = agent.make_engine("claude-code", "claude-haiku-5-5", binary="/usr/bin/claude-test")
        self.assertEqual(engine.command()[-2:], ["--model", "claude-haiku-5-5"])
        self.assertIsInstance(agent.make_engine("codex"), agent.CodexEngine)
        with self.assertRaisesRegex(ValueError, "Unknown engine"):
            agent.make_engine("other")


class CodexEngineTest(unittest.TestCase):
    def test_signed_in_codex_answers_through_the_output_file(self):
        calls = []

        def run(cmd, **kwargs):
            calls.append((cmd, kwargs))
            if cmd[1:] == ["login", "status"]:
                return subprocess.CompletedProcess(cmd, 0, "Logged in using ChatGPT\n", "")
            Path(cmd[cmd.index("-o") + 1]).write_text(json.dumps(idea()))
            return subprocess.CompletedProcess(cmd, 0, "", "")

        engine = agent.CodexEngine(binary="/usr/bin/codex-test", model="gpt-test", run=run)
        with patch.dict(os.environ, {"OPENAI_API_KEY": "secret"}):
            self.assertEqual(agent.analyse(pack(), engine, clock=FakeClock())["status"], "ok")
        cmd, kwargs = calls[1]
        self.assertEqual(cmd[cmd.index("-m") + 1], "gpt-test")
        self.assertEqual(cmd[cmd.index("--sandbox") + 1], "read-only")
        self.assertIn('web_search="disabled"', cmd)
        self.assertIn("shell_tool", cmd)
        self.assertNotIn("OPENAI_API_KEY", kwargs["env"])
        self.assertIn('"evidence"', kwargs["input"])

    def test_not_signed_in_fails_after_one_retry(self):
        run = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "Not logged in", "")
        result = agent.analyse(pack(), agent.CodexEngine(binary="/x", run=run), clock=FakeClock())
        self.assertEqual(result["status"], "analysis_failed")
        self.assertIn("not signed in with ChatGPT", result["error"])

    def test_model_list_comes_from_the_codex_cache(self):
        with TemporaryDirectory() as folder:
            cache = Path(folder) / "models.json"
            cache.write_text(json.dumps({"models": [{"slug": "a", "display_name": "A", "visibility": "list"},
                                                    {"slug": "b", "display_name": "B", "visibility": "hide"}]}))
            self.assertEqual(agent.codex_models(cache), [("a", "A")])
            self.assertEqual(agent.codex_models(Path(folder) / "missing.json"), [])


class HardRuleTest(unittest.TestCase):
    def enforce(self, output, p=None, when=at(11, 0)):
        return agent.enforce(output, p or pack(), when)

    def test_valid_long_is_actionable_with_reward_risk_from_code(self):
        result = self.enforce(idea(reward_risk=9.0))
        self.assertTrue(result["actionable"])
        self.assertEqual(result["reward_risk"], 2.4)  # (106.5 - 100.5) / (100.5 - 98)
        self.assertIn("recomputed in code", result["rule_notes"][0])

    def test_blockers_convert_to_no_trade(self):
        cases = [
            (idea(targets=(104.0,)), pack(), at(11, 0), "below 2"),
            (idea(), pack(), at(9, 44), "09:45 to 14:45"),
            (idea(), pack(), at(14, 46), "09:45 to 14:45"),
            (idea(), pack(meetings=["2026-12-08"]), at(11, 0), "within 2 sessions"),
            (idea(), pack(ban=True), at(11, 0), "ban period"),
            (idea(), pack(ban=None), at(11, 0), "could not be checked"),
            (idea(stop=102.0), pack(), at(11, 0), "wrong side"),
        ]
        for output, p, when, reason in cases:
            with self.subTest(reason=reason):
                result = self.enforce(output, p, when)
                self.assertEqual((result["verdict"], result["actionable"]), ("no_trade", False))
                self.assertIn(reason, result["no_trade_reason"])

    def test_meeting_beyond_two_sessions_is_allowed(self):
        self.assertTrue(self.enforce(idea(), pack(meetings=["2026-12-09"]))["actionable"])

    def test_unknown_checks_cap_confidence_and_low_is_watch_only(self):
        capped = self.enforce(idea(confidence="high"), pack(unknown=["sector: unknown"]))
        self.assertEqual(capped["confidence"], "medium")
        self.assertTrue(capped["actionable"])
        low = self.enforce(idea(confidence="low"))
        self.assertEqual((low["verdict"], low["actionable"]), ("long", False))
        self.assertIn("watch only", low["rule_notes"][-1])

    def test_short_side(self):
        short = idea(verdict="short", zone=(100.0, 101.0), stop=103.0, targets=(95.0,))
        self.assertTrue(self.enforce(short)["actionable"])

    def test_at_most_five_actionable_a_day(self):
        results = [self.enforce(idea(symbol=s, confidence=c, targets=(t,)), pack(symbol=s))
                   for s, c, t in [("A", "medium", 106.5), ("B", "high", 106.5), ("C", "medium", 108.0),
                                   ("D", "medium", 107.0), ("E", "high", 107.0), ("F", "medium", 106.0)]]
        agent.cap_actionable(results, already_today=1)
        kept = [r["symbol"] for r in results if r["actionable"]]
        self.assertEqual(kept, ["B", "C", "D", "E"])  # Four slots: high first, then reward-to-risk.
        self.assertIn("Daily limit", next(r for r in results if r["symbol"] == "A")["rule_notes"][-1])


if __name__ == "__main__":
    unittest.main()
