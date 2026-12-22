#!/usr/bin/env bash
set -uo pipefail

[ "$#" -eq 1 ] || { echo "usage: pytest_cache.sh <command>" >&2; exit 2; }
[ -n "${WORK:-}" ] || { echo "pytest_cache.sh: WORK is not set" >&2; exit 2; }
command_text=$1
mkdir -p "$WORK/pytest-cache"
key=$WORK/pytest-cache/$(printf '%s' "$command_text" | sha256sum | cut -c1-16)

if mkdir "$key.lock" 2> /dev/null; then
  env -u ORGANON_LEGACY_DB -u PSCPP_DB bash -o pipefail -c "$command_text" > "$key.out" 2>&1
  printf '%s\n' "$?" > "$key.tmp"
  mv "$key.tmp" "$key.exit"
else
  until [ -f "$key.exit" ]; do sleep 2; done
fi
cat "$key.out"
exit "$(cat "$key.exit")"
