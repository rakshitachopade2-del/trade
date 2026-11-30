#!/bin/zsh
set -eu
cd -- "$(dirname -- "$0")/.."
exec .venv/bin/python -m backend.app.kite_capture --universe --watch
