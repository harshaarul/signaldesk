#!/bin/sh
set -eu
PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$PROJECT_DIR"
if [ ! -x .venv/bin/python ]; then
  echo "Run Setup_Project.command first, then run this command again."
  exit 1
fi
exec .venv/bin/python scripts/train_models.py "$@"
