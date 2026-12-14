#!/bin/zsh
set -eu
cd -- "$(dirname -- "$0")"
if [[ ! -f frontend/dist/index.html ]]; then
    npm --prefix frontend run build
fi
url=http://127.0.0.1:8000/desk
ready() {
    /usr/bin/curl -fsS --max-time 1 http://127.0.0.1:8000/api/ideas/settings 2>/dev/null | /usr/bin/grep -q '"ai_enabled"' &&
        /usr/bin/curl -fsS --max-time 1 http://127.0.0.1:8000/api/workspace/brief-schedule 2>/dev/null | /usr/bin/grep -q '"scheduled_at"' &&
        /usr/bin/curl -fsS --max-time 2 http://127.0.0.1:8000/api/workspace/stock-review 2>/dev/null | /usr/bin/grep -q '"data"' &&
        /usr/bin/curl -fsS --max-time 1 http://127.0.0.1:8000/api/workspace/charts 2>/dev/null | /usr/bin/grep -q '"rule_version"' &&
        /usr/bin/curl -fsS --max-time 1 "$url" 2>/dev/null | /usr/bin/grep -q 'id="root"'
}
if ready; then
    /usr/bin/open "$url"
    exit
fi
if /usr/sbin/lsof -nP -iTCP:8000 -sTCP:LISTEN >/dev/null; then
    print 'Port 8000 is occupied. Close the previous research server or run the project on a free port.'
    exit 1
fi
.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for i in {1..60}; do
    if ready; then
        /usr/bin/open "$url"
        wait "$server"
        exit
    fi
    if ! kill -0 "$server" 2>/dev/null; then wait "$server"; exit 1; fi
    sleep 0.25
done
print 'The desk could not start. Check the server output in this terminal.'
exit 1
