#!/bin/zsh
set -eu
cd -- "$(dirname -- "$0")/.."
exec .venv/bin/python -m backend.app.session_scanner
