#!/bin/sh
set -eu
PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$PROJECT_DIR"
python3 -c 'import sys; assert (3,9) <= sys.version_info < (3,13), "Use Python 3.9 through 3.12 for the pinned model environment."'
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install -r requirements.txt
echo "Setup complete. Run Start_Project.command to open SignalDesk."
