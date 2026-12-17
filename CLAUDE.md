@AGENTS.md
@strategies/RESEARCH_RUNBOOK.md

When resuming strategy work, read the last dated checkpoint in `strategies/RESEARCH_LOG.md` and the newest entry in `docs/STATUS.md`. Resume the recorded next action only within the owner's request. Leave a sanitized checkpoint when the research changes. A new chat does not start collection or a trial.

For Trade ideas engineering follow the phase order in `docs/AI_TRADE_IDEAS_PLAN.md`. Check current operating limits in `docs/API_CONTRACT.md` before relying on an older build plan. Record actual checks and limitations in `docs/STATUS.md`.

Run backend commands from the repository root with `.venv/bin/python`. Checks include `.venv/bin/python -m unittest discover -s backend/tests -q`, `npm --prefix frontend test -- --maxWorkers=2` and `npm --prefix frontend run build`.
