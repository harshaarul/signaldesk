#!/usr/bin/env bash
set -euo pipefail
: "${SIGNALDESK_ACCESS_PASSWORD:?Set a workspace password in Render before starting}"
export SIGNALDESK_PUBLIC_HOST="${SIGNALDESK_PUBLIC_HOST:-${RENDER_EXTERNAL_HOSTNAME:-}}"
: "${SIGNALDESK_PUBLIC_HOST:?Set the public HTTPS hostname for this service}"
export PORT="${PORT:-10000}"
export SIGNALDESK_ACCESS_USER="${SIGNALDESK_ACCESS_USER:-analyst}"
[[ "$PORT" =~ ^[0-9]+$ ]] && (( PORT > 0 && PORT < 65536 )) || { echo 'Invalid PORT'; exit 1; }
[[ "$SIGNALDESK_PUBLIC_HOST" =~ ^[a-zA-Z0-9.-]+$ ]] || { echo 'Invalid external hostname'; exit 1; }
[[ "$SIGNALDESK_ACCESS_USER" =~ ^[a-zA-Z0-9_-]+$ ]] || { echo 'Invalid access user'; exit 1; }
(( ${#SIGNALDESK_ACCESS_PASSWORD} >= 16 )) || { echo 'Use a workspace password of at least 16 characters'; exit 1; }
umask 077
printf '%s\n' "$SIGNALDESK_ACCESS_PASSWORD" | htpasswd -iBc /tmp/signaldesk.htpasswd "$SIGNALDESK_ACCESS_USER" >/dev/null 2>&1
chown root:www-data /tmp/signaldesk.htpasswd
chmod 640 /tmp/signaldesk.htpasswd
unset SIGNALDESK_ACCESS_PASSWORD
envsubst '${PORT} ${SIGNALDESK_PUBLIC_HOST}' < /app/deployment/nginx.conf.template > /tmp/signaldesk-nginx.conf
nginx -t -c /tmp/signaldesk-nginx.conf
if [[ "${SIGNALDESK_MODE:-full}" == free ]]; then
  python deployment/free_server.py &
else
  python -m app.server &
fi
app_pid=$!
nginx -c /tmp/signaldesk-nginx.conf -g 'daemon off;' &
proxy_pid=$!
stop() { kill "$app_pid" "$proxy_pid" 2>/dev/null || true; wait "$app_pid" "$proxy_pid" 2>/dev/null || true; }
trap stop EXIT
trap 'exit 0' TERM INT
set +e
wait -n "$app_pid" "$proxy_pid"
status=$?
set -e
exit "$status"
