"""One explicit desk request. Local filters never start a model or download a ban list."""

from datetime import timedelta
import json
import subprocess

from fastapi import HTTPException

from ..session_cutoff import CollectionEnded
from . import agent, ledger, worker


def choice():
    with ledger.read_only() as db:
        if not ledger.ai_enabled(db):
            raise HTTPException(409, "Select a subscription engine before requesting AI.")
        return ledger.engine_choice(db)


def subscription_engine(clock, deadline):
    """Use only the local owner's selected CLI and stop spawning calls if that choice changes."""
    name, model = choice()
    if name not in agent.ENGINES:
        raise HTTPException(409, "Select a supported subscription engine.")

    def run(command, *, timeout, **options):
        def bounded(args, seconds, kwargs):
            with ledger.read_only() as db:
                if not ledger.ai_enabled(db) or ledger.engine_choice(db) != (name, model):
                    raise agent.EngineError("AI settings changed. Reanalyze to use the current selection.")
            remaining = (deadline - clock()).total_seconds()
            if remaining <= 0:
                raise CollectionEnded
            return subprocess.run(args, timeout=min(seconds, remaining), **kwargs)

        # CodexEngine checks for a ChatGPT login itself. For Claude, check the
        # sign-in in the same isolated environment before passing any evidence.
        if name == "claude-code":
            status = bounded([command[0], "auth", "status"], 8, {k: v for k, v in options.items() if k != "input"})
            try:
                method = json.loads(status.stdout).get("authMethod")
            except (ValueError, TypeError, AttributeError):
                method = None
            if status.returncode or method != "claude.ai":
                raise agent.EngineError("Sign in to Claude Code with your Claude subscription on this Mac.")
        return bounded(command, timeout, options)

    return agent.make_engine(name, model=model, run=run)


def check(scan, now, clock, deadline, use_ai):
    """Keep the chart, prices and news tied to the exact observation the user requested."""
    from ..workspace_catalysts import review_scan

    def ban(at):
        # The public file has an eight-second network timeout. Do not start the
        # check if it could cross the cutoff. Missing coverage stays unknown.
        if not use_ai or clock() + timedelta(seconds=8) >= deadline:
            return None
        data = worker.fetch_ban_list(at)
        return {**data, "as_of": clock().isoformat()} if data else None

    readers = worker.Readers(scan=lambda _: review_scan(scan), wall=clock, deadline=deadline, ban=ban)
    engine = subscription_engine(clock, deadline) if use_ai else None
    return worker.run_cycle(now, engine=engine, readers=readers)
