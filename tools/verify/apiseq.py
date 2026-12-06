#!/usr/bin/env python3
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_BASE = "http://127.0.0.1:${ORGANON_PORT}/api/v1"
DEFAULT_TIMEOUT_S = 120
DEFAULT_STATUS = 200
REQUEST_TIMEOUT_S = 300
POLL_INTERVAL_S = 1
PLACEHOLDER = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
EXIT_FAILED_STEP = 1
EXIT_USAGE = 2


class StepFailed(Exception):
    pass


def substitute_text(text: str, variables: dict) -> object:
    whole = PLACEHOLDER.fullmatch(text)
    if whole:
        return lookup(whole.group(1), variables)

    def replace(match: re.Match) -> str:
        value = lookup(match.group(1), variables)
        return value if isinstance(value, str) else json.dumps(value)

    return PLACEHOLDER.sub(replace, text)


def lookup(name: str, variables: dict) -> object:
    if name in variables:
        return variables[name]
    if name in os.environ:
        return os.environ[name]
    raise StepFailed(f"unknown variable ${{{name}}}: not saved and not in the environment")


def substitute(value: object, variables: dict) -> object:
    if isinstance(value, str):
        return substitute_text(value, variables)
    if isinstance(value, list):
        return [substitute(item, variables) for item in value]
    if isinstance(value, dict):
        return {key: substitute(item, variables) for key, item in value.items()}
    return value


def run_jq(expression: str, document: str, compact: bool) -> subprocess.CompletedProcess:
    flag = "-c" if compact else "-e"
    return subprocess.run(["jq", flag, expression], input=document, capture_output=True, text=True, check=False)


def jq_is_true(expression: str, document: str) -> bool:
    result = run_jq(expression, document, compact=False)
    return result.returncode == 0 and result.stdout.strip() == "true"


def jq_value(expression: str, document: str) -> object:
    result = run_jq(expression, document, compact=True)
    if result.returncode != 0:
        raise StepFailed(f"jq failed on '{expression}': {result.stderr.strip()}")
    value = json.loads(result.stdout.strip().splitlines()[0])
    if value is None:
        raise StepFailed(f"save expression '{expression}' gave null")
    return value


def post(url: str, body: object) -> tuple[int, str]:
    if not url.startswith(("http://", "https://")):
        raise StepFailed(f"only http and https URLs are allowed: {url}")
    request = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_S) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()
    except OSError as error:
        raise StepFailed(f"request to {url} failed: {error}") from error


def check_response(step: dict, status: int, text: str) -> None:
    expected = step.get("expect_status", DEFAULT_STATUS)
    if status != expected:
        raise StepFailed(f"status {status}, expected {expected}; response: {text}")


def call_until(step: dict, url: str, body: object, variables: dict) -> tuple[int, str]:
    until = substitute(step["until"], variables)
    deadline = time.monotonic() + step.get("timeout_s", DEFAULT_TIMEOUT_S)
    while True:
        status, text = post(url, body)
        check_response(step, status, text)
        if jq_is_true(until, text):
            return status, text
        if time.monotonic() >= deadline:
            raise StepFailed(f"timeout: '{until}' was not true within {step.get('timeout_s', DEFAULT_TIMEOUT_S)} s; last response: {text}")
        time.sleep(POLL_INTERVAL_S)


def run_step(step: dict, base: str, variables: dict) -> dict:
    url = f"{base.rstrip('/')}/{substitute(step['op'], variables)}"
    body = substitute(step.get("body", {}), variables)
    if "until" in step:
        status, text = call_until(step, url, body, variables)
    else:
        status, text = post(url, body)
        check_response(step, status, text)
    if "expect" in step:
        expression = substitute(step["expect"], variables)
        if not jq_is_true(expression, text):
            raise StepFailed(f"expect '{expression}' is not true; response: {text}")
    return {name: jq_value(substitute(expression, variables), text) for name, expression in step.get("save", {}).items()}


def load_variables(path: Path | None) -> dict:
    if path is not None and path.exists():
        return json.loads(path.read_text())
    return {}


def save_variables(path: Path | None, variables: dict) -> None:
    if path is not None:
        path.write_text(json.dumps(variables, indent=2, sort_keys=True) + "\n")


def run_plan(plan: dict, variables: dict) -> int:
    base = substitute(plan.get("base", DEFAULT_BASE), variables)
    for index, step in enumerate(plan["steps"]):
        try:
            variables.update(run_step(step, base, variables))
        except StepFailed as failure:
            print(f"FAIL steps[{index}] op={step.get('op')}: {failure}")
            return EXIT_FAILED_STEP
        print(f"ok steps[{index}] op={step.get('op')}")
    return 0


def default_vars_path() -> Path | None:
    evidence = os.environ.get("EVIDENCE")
    return Path(evidence) / "vars.json" if evidence else None


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a plan of API calls.")
    parser.add_argument("plan", type=Path)
    parser.add_argument("--vars", type=Path, default=default_vars_path(), dest="vars_path")
    arguments = parser.parse_args()
    try:
        plan = json.loads(arguments.plan.read_text())
        plan["steps"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"apiseq.py: bad plan file: {error}", file=sys.stderr)
        return EXIT_USAGE
    variables = load_variables(arguments.vars_path)
    code = run_plan(plan, variables)
    save_variables(arguments.vars_path, variables)
    return code


if __name__ == "__main__":
    sys.exit(main())
