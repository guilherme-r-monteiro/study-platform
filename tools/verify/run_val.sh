#!/usr/bin/env bash
set -uo pipefail

usage() {
  echo "usage: run_val.sh <VAL id> -- <command> [args...]" >&2
  exit 2
}

[ "$#" -ge 3 ] || usage
val_id=$1
[ "$2" = "--" ] || usage
shift 2

if [ -z "${EVIDENCE:-}" ]; then
  echo "run_val.sh: EVIDENCE is not set" >&2
  exit 2
fi
case $val_id in
  *[!A-Za-z0-9_.-]* | "") echo "run_val.sh: bad VAL id: $val_id" >&2; exit 2 ;;
esac

if [ "$#" -eq 1 ]; then
  command_text=$1
else
  command_text=$(printf '%q ' "$@")
fi

folder=$EVIDENCE/$val_id
mkdir -p "$folder"
printf '%s\n' "$command_text" > "$folder/cmd.txt"

started=$(date +%s)
if [ -n "${WORK:-}" ] && [[ $command_text == *'-m pytest '* ]]; then
  "$(dirname "$0")/pytest_cache.sh" "$command_text" > "$folder/out.txt" 2>&1
else
  bash -o pipefail -c "$command_text" > "$folder/out.txt" 2>&1
fi
code=$?
finished=$(date +%s)

printf '%s\n' "$code" > "$folder/exit.txt"
printf '{"val": "%s", "exit": %s, "seconds": %s, "at": "%s"}\n' \
  "$val_id" "$code" "$((finished - started))" "$(date -Iseconds)" >> "$EVIDENCE/results.jsonl"
exit "$code"
