#!/usr/bin/env python3
import json
import os
import platform
import re
import sys
from datetime import datetime
from pathlib import Path

PROFILES = ("desktop", "phone360", "pixel7", "iphone14")
FAILURE_TAIL_LINES = 40
SUFFIX = re.compile(r"\.\d+$")


def evidence_dir() -> Path:
    value = os.environ.get("EVIDENCE")
    if not value:
        sys.exit("report.py: EVIDENCE is not set")
    return Path(value)


def read_results(evidence: Path) -> list[dict]:
    results_file = evidence / "results.jsonl"
    if not results_file.exists():
        return []
    return [json.loads(line) for line in results_file.read_text().splitlines() if line.strip()]


def group_by_val(results: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for record in results:
        groups.setdefault(SUFFIX.sub("", record["val"]), []).append(record)
    return groups


def is_step_val(val: str, step: str) -> bool:
    return val.startswith(f"VAL_DEV_{step}_") or val == "VAL_DEV_PROTECTED"


def evidence_folders(evidence: Path, records: list[dict]) -> str:
    names = [record["val"] for record in records if (evidence / record["val"]).is_dir()]
    return ", ".join(f"{name}/" for name in names)


def table_rows(evidence: Path, groups: dict[str, list[dict]]) -> list[str]:
    rows = []
    for val, records in groups.items():
        failed = any(record["exit"] != 0 for record in records)
        seconds = sum(record["seconds"] for record in records)
        rows.append(
            f"| {val} | {len(records)} | {'fail' if failed else 'pass'} | {seconds} | {evidence_folders(evidence, records)} |"
        )
    return rows


def table(evidence: Path, groups: dict[str, list[dict]]) -> str:
    header = ["| VAL | Commands | Result | Seconds | Evidence |", "|---|---|---|---|---|"]
    rows = table_rows(evidence, groups)
    return "\n".join(header + (rows or ["| (none) | | | | |"]))


def screenshot_rows(evidence: Path) -> list[str]:
    rows = []
    for png in sorted(evidence.glob("*/*.png")):
        profile = next((name for name in PROFILES if png.stem.endswith(f"-{name}")), "")
        rows.append(f"| {png.parent.name} | {profile} | {png.name} |")
    return rows


def screenshots(evidence: Path) -> str:
    header = ["| VAL | Profile | File |", "|---|---|---|"]
    return "\n".join(header + (screenshot_rows(evidence) or ["| (none) | | |"]))


def read_text(path: Path) -> str:
    return path.read_text(errors="replace") if path.exists() else ""


def failure_entries(evidence: Path, results: list[dict]) -> str:
    entries = []
    for record in results:
        if record["exit"] == 0:
            continue
        folder = evidence / record["val"]
        tail = "\n".join(read_text(folder / "out.txt").splitlines()[-FAILURE_TAIL_LINES:])
        entries.append(
            f"### {record['val']}\n\nCommand: `{read_text(folder / 'cmd.txt').strip()}`\n\nExit code: {record['exit']}\n\n```text\n{tail}\n```"
        )
    return "\n\n".join(entries) or "(none)"


def render(evidence: Path) -> str:
    step = os.environ.get("STEP", "")
    results = read_results(evidence)
    groups = group_by_val(results)
    step_groups = {val: records for val, records in groups.items() if is_step_val(val, step)}
    regression_groups = {val: records for val, records in groups.items() if val not in step_groups}
    passed = bool(results) and all(record["exit"] == 0 for record in results)
    commit = read_text(evidence / "commit.txt").strip()
    host = " ".join(platform.uname())
    return f"""# Verification report: {step}

| Field | Value |
|---|---|
| Step | {step} |
| Scope | {os.environ.get('SCOPE', 'full')} |
| Branch | {os.environ.get('BRANCH', '')} |
| Commit | {commit} |
| Date | {datetime.now().astimezone().isoformat(timespec='seconds')} |
| Host | {host} |
| Result | {'PASS' if passed else 'FAIL'} |

## 1. Step VALs

{table(evidence, step_groups)}

## 2. Regression VALs

{table(evidence, regression_groups)}

## 3. Screenshots

{screenshots(evidence)}

## 4. Failures

{failure_entries(evidence, results)}
"""


def main() -> int:
    sys.stdout.write(render(evidence_dir()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
