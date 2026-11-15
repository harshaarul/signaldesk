#!/bin/sh
set -eu
PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$PROJECT_DIR"
echo "SignalDesk — Customer intelligence"
echo "Open http://127.0.0.1:8765 in your browser. Keep this terminal open."
if /usr/bin/curl -fsS http://127.0.0.1:8765/api/health 2>/dev/null | /usr/bin/grep -q '"status": "ok"'; then
  /usr/bin/open http://127.0.0.1:8765
  echo "The project is already running."
else
  (sleep 2; /usr/bin/open http://127.0.0.1:8765) &
  exec ./run.sh
fi
