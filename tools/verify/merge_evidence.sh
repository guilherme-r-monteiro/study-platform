#!/usr/bin/env bash
set -uo pipefail

[ "$#" -ge 3 ] || { echo "usage: merge_evidence.sh <parts folder> <run id> <step id>..." >&2; exit 2; }
[ -n "${EVIDENCE:-}" ] || { echo "merge_evidence.sh: EVIDENCE is not set" >&2; exit 2; }
parts=$1
run_id=$2
shift 2
mkdir -p "$EVIDENCE/jobs"

missing_job() {
  printf '{"val": "VAL_JOB_%s", "exit": 1, "seconds": 0, "at": "%s"}\n' "$1" "$(date -Iseconds)" >> "$EVIDENCE/results.jsonl"
}

for id in "$@"; do
  part=$parts/part-$id-$run_id
  if [ ! -s "$part/results.jsonl" ]; then
    missing_job "$id"
    continue
  fi
  cat "$part/results.jsonl" >> "$EVIDENCE/results.jsonl"
  [ -f "$EVIDENCE/commit.txt" ] || cp "$part/commit.txt" "$EVIDENCE/commit.txt"
  mkdir -p "$EVIDENCE/jobs/$id"
  for entry in "$part"/*; do
    case $(basename "$entry") in
      VAL_*) cp -r "$entry" "$EVIDENCE/" ;;
      *) cp -r "$entry" "$EVIDENCE/jobs/$id/" ;;
    esac
  done
done
