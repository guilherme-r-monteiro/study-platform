#!/usr/bin/env bash
set -uo pipefail

HEALTH_WAIT_SECONDS=60
STOP_WAIT_SECONDS=10

usage() {
  echo "usage: serve.sh start|stop" >&2
  exit 2
}

require_variable() {
  if [ -z "${!1:-}" ]; then
    echo "serve.sh: $1 is not set" >&2
    exit 2
  fi
}

health_ok() {
  [ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 "$health_url")" = "200" ]
}

process_alive() {
  kill -0 "$1" 2>/dev/null
}

start_server() {
  if [ -z "${SERVE_CMD:-}" ]; then
    require_variable ORGANON_PORT
    SERVE_CMD="organon serve --port $ORGANON_PORT"
  fi
  if [ -z "${HEALTH_URL:-}" ]; then
    require_variable ORGANON_PORT
    HEALTH_URL="http://127.0.0.1:$ORGANON_PORT/api/v1/health"
  fi
  health_url=$HEALTH_URL
  if [ -e "$pid_file" ] && process_alive "$(cat "$pid_file")"; then
    echo "serve.sh: a server is already running (pid $(cat "$pid_file"))" >&2
    exit 1
  fi
  setsid bash -c "exec $SERVE_CMD" >> "$log_file" 2>&1 < /dev/null &
  pid=$!
  echo "$pid" > "$pid_file"
  for _ in $(seq "$HEALTH_WAIT_SECONDS"); do
    if health_ok; then
      echo "serve.sh: healthy at $health_url (pid $pid)"
      exit 0
    fi
    process_alive "$pid" || break
    sleep 1
  done
  echo "serve.sh: no status 200 from $health_url within ${HEALTH_WAIT_SECONDS}s; see $log_file" >&2
  stop_server
  exit 1
}

stop_server() {
  [ -e "$pid_file" ] || { echo "serve.sh: no pid file; nothing to stop"; return 0; }
  pid=$(cat "$pid_file")
  kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null
  for _ in $(seq "$STOP_WAIT_SECONDS"); do
    process_alive "$pid" || break
    sleep 1
  done
  if process_alive "$pid"; then
    kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null
  fi
  rm -f "$pid_file"
  echo "serve.sh: stopped (log kept in $log_file)"
}

[ "$#" -eq 1 ] || usage
require_variable EVIDENCE
require_variable WORK
log_file=$EVIDENCE/server.log
pid_file=$WORK/server.pid

case $1 in
  start) start_server ;;
  stop) stop_server ;;
  *) usage ;;
esac
