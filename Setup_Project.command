#!/bin/bash
set -e
PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec /bin/bash "$PROJECT_DIR/Open_SignalDesk.command" --setup-only "$@"
