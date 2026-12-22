#!/usr/bin/env python3
import argparse
import re
import sys
from itertools import takewhile
from pathlib import Path

DEFAULT_STEPS_DIR = Path("docs/roadmap/steps")
PROTOCOL_FILE = "verification-protocol.md"
SETUP_ONLY = """run_val.sh() {
  case "$*" in *'-m pytest '* | *'browse.py --'*) return 0 ;; esac
  local id=$1 started=$SECONDS code
  shift 2
  if [ "$#" -eq 1 ]; then bash -o pipefail -c "$1"; else "$@"; fi >> "$EVIDENCE/setup.log" 2>&1
  code=$?
  echo "== $id exit $code in $((SECONDS - started)) s" >> "$EVIDENCE/setup.log"
  return "$code"
}"""
STEP_ID = re.compile(r"\b(?:F0|D0|S\d{2}[A-Z])\b")
FENCE = re.compile(r"^```(\w*)\s*$")
LIMIT = re.compile(r"limit:\s*(chromium-only|webkit-only)")
PROFILES_BY_LIMIT = {"chromium-only": "desktop,phone360,pixel7", "webkit-only": "iphone14"}
SAVED_FILE = re.compile(r"`\$WORK/([\w.-]+)`")
NOT_SAVED_FENCES = {"bash", "gherkin"}
FILE_END = "ORGANON_KIT_FILE"
SERVER_START = "serve.sh start"
SEED_NAME = re.compile(r"SEED_\w+")
SEED_LIST_LINE = re.compile(r"^(?:Setup:|(?:Save|Run) SEED_)")
SEED_DEFINITION = re.compile(r"^(?:\*\*|Seed `)(SEED_\w+)")
SEED_RUNNER = "apiseq.py"
SHARED_VARS = "$EVIDENCE/vars.json"
VAL_LINE = "run_val.sh "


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


def fences(lines: list[str]) -> list[tuple[str, str, list[str]]]:
    found: list[tuple[str, str, list[str]]] = []
    prose: list[str] = []
    language: str | None = None
    body: list[str] = []
    for line in lines:
        fence = FENCE.match(line)
        if language is None and fence:
            language, body = fence.group(1), []
        elif language is not None and fence:
            found.append((language, "\n".join(prose), body))
            language, prose = None, []
        elif language is not None:
            body.append(line)
        else:
            prose.append(line)
    return found


def saved_file(prose_line: str) -> str:
    match = SAVED_FILE.search(prose_line)
    return match.group(1) if match else ""


def write_file(name: str, body: list[str]) -> str:
    executable = f'\nchmod +x "$WORK/{name}"' if name.endswith(".sh") else ""
    return f"cat > \"$WORK/{name}\" <<'{FILE_END}'\n" + "\n".join(body) + f"\n{FILE_END}{executable}\n"


def val_blocks(steps_dir: Path, step: str) -> list[tuple[str, str]]:
    blocks: list[tuple[str, str]] = []
    limit = ""
    language: str | None = None
    current: list[str] = []
    last_prose = ""
    for line in section(step_file(steps_dir, step).read_text(encoding="utf-8"), 7):
        fence = FENCE.match(line)
        if language is None and fence:
            language, current = fence.group(1), []
        elif language is not None and fence:
            if language == "bash":
                blocks.append((limit, "\n".join(current) + "\n"))
                limit = ""
            elif language not in NOT_SAVED_FENCES and saved_file(last_prose):
                blocks.append(("", write_file(saved_file(last_prose), current)))
            language, last_prose = None, ""
        elif language == "bash":
            current.append(line)
        else:
            current.append(line)
            limit_match = LIMIT.search(line)
            limit = PROFILES_BY_LIMIT[limit_match.group(1)] if limit_match else limit
            last_prose = line if language is None and line.strip() else last_prose
    return blocks


def heredoc(lines: list[str], file_name: str) -> list[str]:
    opening = f'cat > "$work/{file_name.lower()}" <<'
    start = next((index for index, line in enumerate(lines) if line.lower().startswith(opening)), None)
    if start is None:
        return []
    end = lines[start].split("<<")[1].strip("'\"")
    return list(takewhile(lambda line: line != end, lines[start + 1 :]))


def defined_seeds(document: Path) -> dict[str, tuple[str, list[str]]]:
    if not document.is_file():
        return {}
    seeds: dict[str, tuple[str, list[str]]] = {}
    for language, prose, body in fences(section(document.read_text(encoding="utf-8"), 7)):
        definitions = [(match.group(1), line) for line in prose.splitlines() if (match := SEED_DEFINITION.match(line))]
        if not definitions:
            continue
        name, line = definitions[-1]
        source_name = saved_file(line) or f"{name}.json"
        plan = heredoc(body, source_name) if language == "bash" else body
        file_name = name.lower() + Path(source_name).suffix
        seeds = {**seeds, name: (file_name, plan)} if plan else seeds
    return seeds


def all_seeds(steps_dir: Path, protocol: Path) -> dict[str, tuple[str, list[str]]]:
    documents = [*sorted(steps_dir.glob("*.md")), protocol]
    return {name: seed for document in documents for name, seed in defined_seeds(document).items()}


def seed_command(file_name: str) -> str:
    if file_name.endswith(".py"):
        return f'python "$WORK/{file_name}"'
    return f'{SEED_RUNNER} "$WORK/{file_name}" --vars "{SHARED_VARS}"'


def bash_lines(lines: list[str]) -> list[str]:
    return [line for language, _, body in fences(lines) if language == "bash" for line in body]


def before_vals(lines: list[str]) -> list[str]:
    return list(takewhile(lambda line: not line.lstrip().startswith(VAL_LINE), lines))


def setup_prose(lines: list[str]) -> list[str]:
    first_fence = next((index for index, line in enumerate(lines) if FENCE.match(line)), len(lines))
    return lines[:first_fence]


def runs_seed(line: str, name: str) -> bool:
    uses_shared_vars = SHARED_VARS in line or "--vars" not in line
    return SEED_RUNNER in line and uses_shared_vars and re.search(rf"\b{name}\b", line, re.IGNORECASE) is not None


def setup_seeds(prose: list[str], commands: list[str]) -> list[str]:
    names = [name for line in prose if SEED_LIST_LINE.match(line) for name in SEED_NAME.findall(line)]
    return [name for name in dict.fromkeys(names) if not any(runs_seed(line, name) for line in commands)]


def setup_text(steps_dir: Path, protocol: Path, step: str) -> str:
    lines = section(step_file(steps_dir, step).read_text(encoding="utf-8"), 7)
    prose, commands = setup_prose(lines), bash_lines(lines)
    parts: list[str] = []
    if any(SERVER_START in line for line in prose) and not any(line.strip() == SERVER_START for line in before_vals(commands)):
        parts.append("serve.sh stop\nserve.sh start")
    seeds = all_seeds(steps_dir, protocol)
    for name in setup_seeds(prose, commands):
        if name not in seeds:
            sys.exit(f"extract_vals.py: the setup text of {step} names {name}, but neither {protocol.name} nor a step file defines it")
        file_name, body = seeds[name]
        parts.append(write_file(file_name, body) + seed_command(file_name))
    return "\n".join(parts)


def script_text(steps_dir: Path, step: str, setup_only: bool = False, protocol: Path | None = None) -> str:
    parts = [f"# VALs of {step}"] + ([SETUP_ONLY] if setup_only else [])
    setup = setup_text(steps_dir, protocol or steps_dir.parent / PROTOCOL_FILE, step)
    parts = parts + ([setup] if setup else [])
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
    mode.add_argument("--setup", action="store_true", help="print the script with run_val.sh calls run without a record, pytest and browse.py calls skipped")
    arguments = parser.parse_args()
    if arguments.order:
        print("\n".join(dependency_order(arguments.steps_dir, arguments.step)))
    else:
        sys.stdout.write(script_text(arguments.steps_dir, arguments.step, arguments.setup))
    return 0


if __name__ == "__main__":
    sys.exit(main())
