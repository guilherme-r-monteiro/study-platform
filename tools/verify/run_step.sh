#!/usr/bin/env bash
set -uo pipefail

usage() {
  echo "usage: run_step.sh <STEP>, with SCOPE=full (default) or SCOPE=step" >&2
  exit 2
}

[ "$#" -eq 1 ] || usage
step=$1
scope=${SCOPE:-full}
case $scope in full | step) ;; *) usage ;; esac
for variable in EVIDENCE WORK; do
  if [ -z "${!variable:-}" ]; then
    echo "run_step.sh: $variable is not set" >&2
    exit 2
  fi
done
kit=$(cd "$(dirname "$0")" && pwd)
export STEP=$step SCOPE=$scope
mkdir -p "$WORK/vals"

check_protected_files() {
  [ "$step" != "F0" ] || return 0
  git rev-parse --verify --quiet origin/main > /dev/null || return 0
  "$kit/run_val.sh" VAL_DEV_PROTECTED -- "git diff --quiet origin/main...HEAD -- tools/verify tests/fixtures/corpus"
}

script_mode() {
  if [ "$scope" = step ] && [ "$1" != "$step" ]; then echo --setup; else echo --script; fi
}

run_step_vals() {
  local id=$1 mode
  mode=$(script_mode "$id")
  python "$kit/extract_vals.py" "$id" "$mode" > "$WORK/vals/$id.sh" || return 1
  bash "$WORK/vals/$id.sh"
}

order=$(python "$kit/extract_vals.py" "$step" --order) || exit 1
for id in $order; do
  [ "$(script_mode "$id")" = --script ] || continue
  python "$kit/extract_vals.py" "$id" --pytest
done | sort -u | while IFS= read -r command_text; do
  [ -z "$command_text" ] || "$kit/pytest_cache.sh" "$command_text" > /dev/null 2>&1 &
done
for id in $order; do
  echo "== $(script_mode "$id") of $id ($scope scope)"
  run_step_vals "$id" || echo "run_step.sh: VAL script of $id ended with an error"
done
check_protected_files
python "$kit/report.py" > "$EVIDENCE/report.md"
grep -q '^| Result | PASS |' "$EVIDENCE/report.md"
