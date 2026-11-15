#!/bin/sh
set -eu
PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$PROJECT_DIR"
if [ -x "$PROJECT_DIR/.venv/bin/python" ]; then
  PROJECT_PYTHON="$PROJECT_DIR/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PROJECT_PYTHON=$(command -v python3)
else
  echo "Python 3.9 or later is required. Install Python from python.org, then run this file again."
  exit 1
fi
"$PROJECT_PYTHON" -c 'import sys; assert sys.version_info >= (3,9), "Python 3.9 or later is required"'
if ! "$PROJECT_PYTHON" -c 'import sklearn, joblib, numpy' >/dev/null 2>&1; then
  echo "The trained sentiment model requires its Python packages. Run Setup_Project.command once, then start again."
  exit 1
fi
exec "$PROJECT_PYTHON" -m app.server "$@"
