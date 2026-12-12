#!/usr/bin/env python3
import argparse
import re
import sys
from pathlib import Path

DEFAULT_STEPS_DIR = Path("docs/roadmap/steps")
SKIP_SLOW_CHECKS = """run_val.sh() { case "$*" in *'-m pytest '* | *'browse.py --'*) return 0 ;; esac; command run_val.sh "$@"; }"""
STEP_ID = re.compile(r"\b(?:F0|D0|S\d{2}[A-Z])\b")
FENCE = re.compile(r"^```(\w*)\s*$")
LIMIT = re.compile(r"limit:\s*(chromium-only|webkit-only)")
PROFILES_BY_LIMIT = {"chromium-only": "desktop,phone360,pixel7", "webkit-only": "iphone14"}


def step_file(steps_dir: Path, step: str) -> Path:
    matches = sorted(steps_dir.glob(f"{step}-*.md"))
    if not matches:
        sys.exit(f"extract_vals.py: no step file for {step} in {steps_dir}")
    return matches[0]


def section(text: str, number: int) -> list[str]:
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith(f"## {number}.")), None)
    if start is None:
        return []
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return lines[start + 1 : end]


def direct_dependencies(steps_dir: Path, step: str) -> list[str]:
    found: list[str] = []
    for line in section(step_file(steps_dir, step).read_text(encoding="utf-8"), 2):
        if line.startswith("|"):
            first_cell = line.split("|")[1]
            found.extend(match for match in STEP_ID.findall(first_cell) if match not in found)
    return found


def dependency_order(steps_dir: Path, step: str, seen: list[str] | None = None) -> list[str]:
    seen = [] if seen is None else seen
    for dependency in direct_dependencies(steps_dir, step):
        if dependency not in seen:
            dependency_order(steps_dir, dependency, seen)
    if step not in seen:
        seen.append(step)
    return seen


def val_blocks(steps_dir: Path, step: str) -> list[tuple[str, str]]:
    blocks: list[tuple[str, str]] = []
    limit = ""
    current: list[str] | None = None
    for line in section(step_file(steps_dir, step).read_text(encoding="utf-8"), 7):
        fence = FENCE.match(line)
        if current is None and fence and fence.group(1) == "bash":
            current = []
        elif current is not None and fence:
            blocks.append((limit, "\n".join(current) + "\n"))
            current = None
            limit = ""
        elif current is not None:
            current.append(line)
        elif LIMIT.search(line):
            limit = PROFILES_BY_LIMIT[LIMIT.search(line).group(1)]
    return blocks


def script_text(steps_dir: Path, step: str, skip_slow: bool = False) -> str:
    parts = [f"# VALs of {step}"] + ([SKIP_SLOW_CHECKS] if skip_slow else [])
    for limit, body in val_blocks(steps_dir, step):
        parts.append(f"export VAL_PROFILES={limit}" if limit else "unset VAL_PROFILES")
        parts.append(body)
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description="Read the VAL commands of a step file.")
    parser.add_argument("step")
    parser.add_argument("--steps-dir", type=Path, default=DEFAULT_STEPS_DIR)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--order", action="store_true", help="print the steps to run: regression first, the step last")
    mode.add_argument("--script", action="store_true", help="print the VAL commands of the step as a shell script")
    mode.add_argument("--skip-slow", action="store_true", help="print the script with each run_val.sh call that runs pytest or browse.py skipped")
    arguments = parser.parse_args()
    if arguments.order:
        print("\n".join(dependency_order(arguments.steps_dir, arguments.step)))
    else:
        sys.stdout.write(script_text(arguments.steps_dir, arguments.step, arguments.skip_slow))
    return 0


if __name__ == "__main__":
    sys.exit(main())
