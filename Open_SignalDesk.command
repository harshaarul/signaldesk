#!/bin/bash
set -Eeuo pipefail

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PROJECT_DIR="$SCRIPT_DIR"
if [[ ! -f "$PROJECT_DIR/app/server.py" ]]; then
  for candidate in "$SCRIPT_DIR/SignalDesk" "$SCRIPT_DIR/signaldesk" "$SCRIPT_DIR/../SignalDesk" "$SCRIPT_DIR/../signaldesk"; do
    if [[ -f "$candidate/app/server.py" ]]; then PROJECT_DIR=$(CDPATH= cd -- "$candidate" && pwd); break; fi
  done
fi
STATE="$PROJECT_DIR/.signaldesk"
LOCK_OWNED=0
SERVER_PID=""
LOG=""
SETUP_ONLY=0
NO_BROWSER=0
SERVER_ARGS=()
REQUESTED_PORT=""

cleanup() {
  if [[ -n "$SERVER_PID" ]] && kill -0 "$SERVER_PID" 2>/dev/null; then
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
  fi
  if [[ "$LOCK_OWNED" == 1 ]]; then
    rm -f "$STATE/setup.lock/pid"
    rmdir "$STATE/setup.lock" 2>/dev/null || true
  fi
}
fail() {
  trap - ERR
  printf '\nSignalDesk could not finish: %s\n' "$1" >&2
  if [[ -n "$LOG" && -f "$LOG" ]]; then
    printf 'Log: %s\n' "$LOG" >&2
    tail -n 20 "$LOG" >&2
  fi
  printf 'Keep the extracted project folder together. First setup needs internet.\n' >&2
  if [[ -t 0 ]]; then read -r -p 'Press Return to close this window.' _ || true; fi
  exit 1
}
trap cleanup EXIT
trap 'fail "The previous step failed. See the message above."' ERR
trap 'trap - ERR; exit 0' INT TERM HUP

while [[ $# -gt 0 ]]; do
  case "$1" in
    --setup-only) SETUP_ONLY=1 ;;
    --no-browser) NO_BROWSER=1 ;;
    --port) [[ $# -ge 2 ]] || fail "--port needs a number"; REQUESTED_PORT="$2"; shift ;;
    --no-seed) SERVER_ARGS+=("--no-seed") ;;
    --) shift; continue ;;
    --help|-h) printf 'Double-click to check, set up and open SignalDesk.\nOptions: --setup-only, --no-browser, --port NUMBER, --no-seed\n'; exit 0 ;;
    *) fail "Unknown option: $1" ;;
  esac
  shift
done
[[ -f "$PROJECT_DIR/app/server.py" && -f "$PROJECT_DIR/requirements.txt" ]] || fail 'Put this launcher inside the extracted SignalDesk folder, or beside that folder in Downloads.'
cd "$PROJECT_DIR"
mkdir -p "$STATE/tools" "$STATE/runtime" "$STATE/cache" "$STATE/logs"
LOG="$STATE/logs/launcher-$(date +%Y%m%d-%H%M%S)-$$.log"
exec > >(tee -a "$LOG") 2>&1
printf '\nSignalDesk — automatic setup and launch\nProject: %s\n' "$PROJECT_DIR"
export UV_PYTHON_INSTALL_DIR="$STATE/runtime"
export UV_PYTHON_BIN_DIR="$STATE/bin"
export UV_CACHE_DIR="$STATE/cache"
export UV_NO_PROGRESS=1
UV=""
PYTHON=""

compatible() { [[ -x "$1" ]] && "$1" -c 'import sys; raise SystemExit(0 if (3,9) <= sys.version_info[:2] <= (3,12) else 1)' >/dev/null 2>&1; }
health() {
  local data
  data=$(curl --max-time 2 -fsS "http://127.0.0.1:$1/api/health" 2>/dev/null) || return 1
  [[ "$data" == *'"status": "ok"'* && "$data" == *'"max_import_rows"'* && "$data" == *'"version": "2.0.0"'* ]]
}
open_browser() {
  local url="$1"
  printf '\nOpen %s\n' "$url"
  if [[ "$NO_BROWSER" == 1 ]]; then return; fi
  if [[ -n "${SIGNALDESK_BROWSER:-}" ]]; then
    "$SIGNALDESK_BROWSER" "$url" || printf 'Browser could not open automatically. Paste the address above into your browser.\n'
  elif [[ "$(uname -s)" == Darwin ]]; then
    /usr/bin/open "$url" || printf 'Paste the address above into your browser.\n'
  elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$url" || printf 'Paste the address above into your browser.\n'
  else
    printf 'Paste the address above into your browser.\n'
  fi
}

if [[ -n "$REQUESTED_PORT" ]]; then
  [[ "$REQUESTED_PORT" =~ ^[0-9]+$ ]] && (( REQUESTED_PORT >= 1024 && REQUESTED_PORT <= 65535 )) || fail 'Use a port between 1024 and 65535.'
fi
PROBE_PORT="${REQUESTED_PORT:-8765}"
command -v curl >/dev/null 2>&1 || fail 'The system curl download utility is missing. macOS normally includes /usr/bin/curl.'
if [[ "$SETUP_ONLY" == 0 ]] && health "$PROBE_PORT"; then
  printf 'SignalDesk is already running.\n'; open_browser "http://127.0.0.1:$PROBE_PORT"; exit 0
fi
printf '[1/5] Checking the project and setup lock...\n'
for ((attempt=0;attempt<180;attempt++)); do
  if mkdir "$STATE/setup.lock" 2>/dev/null; then
    printf '%s\n' "$$" > "$STATE/setup.lock/pid"; LOCK_OWNED=1; break
  fi
  lock_pid=$(cat "$STATE/setup.lock/pid" 2>/dev/null || true)
  if [[ "$lock_pid" =~ ^[0-9]+$ ]] && ! kill -0 "$lock_pid" 2>/dev/null; then
    rm -f "$STATE/setup.lock/pid"; rmdir "$STATE/setup.lock" 2>/dev/null || true
  else
    if [[ "$attempt" == 0 ]]; then printf 'Another launcher is setting up this project; waiting...\n'; fi
    sleep 1
  fi
done
[[ "$LOCK_OWNED" == 1 ]] || fail 'Another setup is still running. Close its window only if it is stuck, then try again.'
if [[ "$SETUP_ONLY" == 0 ]] && health "$PROBE_PORT"; then
  printf 'SignalDesk is already running.\n'; open_browser "http://127.0.0.1:$PROBE_PORT"; exit 0
fi
for asset in engine/pipeline.py artifacts/model_sentiment.joblib artifacts/model_review_sentiment.joblib artifacts/model_sentiment_card.json artifacts/model_review_sentiment_card.json data/public/amazon_100k/provenance.json; do
  [[ -f "$PROJECT_DIR/$asset" ]] || fail "The extracted project is incomplete: $asset is missing. Extract the complete ZIP again; keep your existing data/signaldesk.sqlite3 safe."
done

ensure_uv() {
  if [[ -n "$UV" ]]; then return; fi
  if [[ -x "$STATE/tools/uv" ]]; then UV="$STATE/tools/uv"; return; fi
  if command -v uv >/dev/null 2>&1; then UV=$(command -v uv); return; fi
  printf 'Downloading the Python setup utility into this project folder...\n'
  curl --fail --location --retry 3 --connect-timeout 20 'https://astral.sh/uv/0.13.5/install.sh' -o "$STATE/tools/install-uv.sh"
  UV_UNMANAGED_INSTALL="$STATE/tools" sh "$STATE/tools/install-uv.sh"
  [[ -x "$STATE/tools/uv" ]] || fail 'The Python setup utility did not install. Check the network connection and try again.'
  UV="$STATE/tools/uv"
}

printf '[2/5] Finding a compatible Python...\n'
if compatible "$PROJECT_DIR/.venv/bin/python"; then
  PYTHON="$PROJECT_DIR/.venv/bin/python"
else
  for name in python3.12 python3.11 python3.10 python3.9 python3; do
    candidate=$(command -v "$name" 2>/dev/null || true)
    if [[ -n "$candidate" ]] && compatible "$candidate"; then PYTHON="$candidate"; break; fi
  done
  if [[ -z "$PYTHON" ]]; then
    ensure_uv
    printf 'A supported Python is missing. Downloading private Python 3.12 (no administrator password)...\n'
    "$UV" python install 3.12 --no-bin
    PYTHON=$("$UV" python find --managed-python 3.12)
  fi
  compatible "$PYTHON" || fail 'A supported Python could not be prepared.'
  if [[ -d "$PROJECT_DIR/.venv" && ! -f "$PROJECT_DIR/.venv/pyvenv.cfg" ]]; then
    fail 'The .venv path contains an unexpected folder. Move that folder aside yourself before setup; it will not be deleted.'
  fi
  if [[ -n "$UV" ]]; then
    "$UV" venv --python "$PYTHON" --seed --clear "$PROJECT_DIR/.venv"
  else
    if ! "$PYTHON" -m venv --clear "$PROJECT_DIR/.venv"; then
      ensure_uv
      "$UV" venv --python "$PYTHON" --seed --clear "$PROJECT_DIR/.venv"
    fi
  fi
  PYTHON="$PROJECT_DIR/.venv/bin/python"
fi
"$PYTHON" -c 'import sys; print("Using Python",sys.version.split()[0])'
printf '[3/5] Checking all required Python packages...\n'
if ! "$PYTHON" - <<'PY'
import importlib.metadata
from pathlib import Path
for line in Path('requirements.txt').read_text().splitlines():
    line=line.strip()
    if not line or line.startswith('#'):continue
    name,expected=line.split('==',1)
    try:actual=importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:raise SystemExit(1)
    if actual!=expected:raise SystemExit(1)
import numpy, scipy, sklearn, joblib, threadpoolctl
PY
then
  printf 'Installing or repairing the pinned application packages...\n'
  if [[ -z "$UV" ]]; then ensure_uv; fi
  "$UV" pip install --python "$PYTHON" --reinstall --only-binary :all: -r "$PROJECT_DIR/requirements.txt"
fi

printf '[4/5] Checking the data and trained models...\n'
"$PYTHON" - <<'PY'
import gzip,hashlib,json,os
from pathlib import Path
import joblib

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda:source.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

for stem in ('model_sentiment','model_review_sentiment'):
    path=Path('artifacts')/(stem+'.joblib')
    card=json.loads(path.with_name(stem+'_card.json').read_text())
    if digest(path)!=card['model_sha256']:raise SystemExit('Model checksum mismatch: '+path.name+'. Extract the complete project ZIP again.')
    model=joblib.load(path)
    if set(model.classes_)!={'negative','neutral','positive'}:raise SystemExit('Unexpected sentiment model classes.')
    model.predict(['target battery context the battery is poor'])
folder=Path('data/public/amazon_100k')
corpus=folder/'normalized_reviews.jsonl'
expected=json.loads((folder/'provenance.json').read_text())['files'][corpus.name]['sha256']
if not corpus.exists() or digest(corpus)!=expected:
    archive=folder/(corpus.name+'.gz')
    if not archive.exists():raise SystemExit('The bundled public corpus is missing or damaged. Extract the complete project ZIP again.')
    print('Unpacking the bundled review data...',flush=True)
    temporary=corpus.with_name(corpus.name+'.setup-'+str(os.getpid()))
    try:
        with gzip.open(archive,'rb') as source,temporary.open('xb') as target:
            for chunk in iter(lambda:source.read(1024*1024),b''):target.write(chunk)
        if digest(temporary)!=expected:raise SystemExit('Bundled corpus checksum mismatch. Download the complete project ZIP again.')
        temporary.replace(corpus)
    finally:
        if temporary.exists():temporary.unlink()
print('Both trained models and the complete review corpus are valid. No training is needed.')
PY
if [[ "$SETUP_ONLY" == 1 ]]; then printf '\nSetup complete. Double-click Open_SignalDesk.command to open the app.\n'; exit 0; fi

printf '[5/5] Starting SignalDesk and waiting for it to be ready...\n'
PORT=$("$PYTHON" - "$REQUESTED_PORT" <<'PY'
import socket,sys
with socket.socket() as sock:
    requested=int(sys.argv[1]) if sys.argv[1] else 0
    if requested:sock.bind(('127.0.0.1',requested))
    else:
        try:sock.bind(('127.0.0.1',8765))
        except OSError:sock.bind(('127.0.0.1',0))
    print(sock.getsockname()[1])
PY
)
SERVER_LOG="$STATE/logs/server-$(date +%Y%m%d-%H%M%S)-$$.log"
"$PYTHON" -u -m app.server --port "$PORT" ${SERVER_ARGS[@]+"${SERVER_ARGS[@]}"} > "$SERVER_LOG" 2>&1 &
SERVER_PID=$!
ready=0
for ((attempt=0;attempt<180;attempt++)); do
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then LOG="$SERVER_LOG"; fail 'The application stopped while starting.'; fi
  if health "$PORT"; then ready=1; break; fi
  sleep 1
done
[[ "$ready" == 1 ]] || { LOG="$SERVER_LOG"; fail 'The server did not become ready. Check the log above.'; }
rm -f "$STATE/setup.lock/pid"; rmdir "$STATE/setup.lock"; LOCK_OWNED=0
printf 'SignalDesk is ready. Initial review analysis may continue in the browser.\n'
open_browser "http://127.0.0.1:$PORT"
printf 'Keep this Terminal window open. Press Control+C here to stop the application.\nServer log: %s\n' "$SERVER_LOG"
wait "$SERVER_PID"
