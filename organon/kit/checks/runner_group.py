import re
import time
from collections.abc import Callable
from dataclasses import dataclass

from playwright.sync_api import Error as PlaywrightError
from pydantic import JsonValue

from organon.kit.checks.frame import READY_STATUS, relative_fixture
from organon.kit.checks.grade import fixture_folder, object_field
from organon.kit.files import FixtureUnreadable, read_object
from organon.kit.harness_server import ChromiumMissing, HarnessSession, harness_session, in_own_thread
from organon.kit.manifest import Manifest
from organon.kit.report import CheckResult, check_result

PROGRAMS_DIR = "programs"
CORRECT = "correct"
WRONG = "wrong"
LOOP = "loop"
MEMORY = "memory"
NETWORK = "network"
FILE = "file"
GRACE_MS = 2000
MS_PER_S = 1000
NOT_FOUND_PATTERN = re.compile(r"not.?found|no such file|ENOENT", re.IGNORECASE)
RUN_SCRIPT = "(message) => window.harness.run(message)"


class RunFailed(Exception):
    pass


@dataclass(frozen=True)
class RunOutcome:
    result: dict[str, JsonValue]
    seconds: float
    leaks: list[str]


@dataclass(frozen=True)
class Program:
    run: dict[str, JsonValue]
    expect: dict[str, JsonValue]

    @property
    def time_limit_ms(self) -> int:
        limit = object_field(self.run, "limits").get("time_ms")
        return limit if isinstance(limit, int) else 0


RunProgram = Callable[[str], tuple[Program, RunOutcome]]
ProgramCheck = Callable[[RunProgram], list[str]]


def run(manifest: Manifest) -> list[CheckResult]:
    return in_own_thread(lambda: _run_in_browser(manifest))


def _run_in_browser(manifest: Manifest) -> list[CheckResult]:
    try:
        with harness_session(manifest) as session:
            return _runner_checks(manifest, session)
    except ChromiumMissing as error:
        return [check_result(check_id, [str(error)]) for check_id in CHECKS]


def _runner_checks(manifest: Manifest, session: HarnessSession) -> list[CheckResult]:
    folder = fixture_folder(manifest, PROGRAMS_DIR)
    correct = folder / f"{CORRECT}.json" if folder else None
    if correct is None or not correct.is_file():
        return [check_result(check_id, [f"no fixture {PROGRAMS_DIR}/{CORRECT}.json"]) for check_id in CHECKS]
    status = _open(session, relative_fixture(manifest, correct))
    if status != READY_STATUS:
        return [check_result(check_id, [f"the runner frame did not become ready: {status}"]) for check_id in CHECKS]
    run_program = _program_runner(manifest, session)
    return [check_result(check_id, _guarded(check, run_program)) for check_id, check in CHECKS.items()]


def _open(session: HarnessSession, fixture: str) -> str:
    try:
        return session.open(fixture)
    except PlaywrightError as error:
        return f"error: {str(error).splitlines()[0]}"


def _guarded(check: ProgramCheck, run_program: RunProgram) -> list[str]:
    try:
        return check(run_program)
    except (RunFailed, FixtureUnreadable) as error:
        return [str(error)]


def _program_runner(manifest: Manifest, session: HarnessSession) -> RunProgram:
    def run_program(name: str) -> tuple[Program, RunOutcome]:
        program = _load_program(manifest, name)
        leaks_before = len(session.leaks())
        started = time.monotonic()
        try:
            result = session.evaluate(RUN_SCRIPT, program.run)
        except PlaywrightError as error:
            raise RunFailed(f"{name}: the run gave no result: {str(error).splitlines()[0]}") from error
        seconds = time.monotonic() - started
        session.settle()
        if not isinstance(result, dict):
            raise RunFailed(f"{name}: the result is not an object")
        return program, RunOutcome(result, seconds, session.leaks()[leaks_before:])

    return run_program


def _load_program(manifest: Manifest, name: str) -> Program:
    folder = fixture_folder(manifest, PROGRAMS_DIR)
    if folder is None or not (folder / f"{name}.json").is_file():
        raise RunFailed(f"no fixture {PROGRAMS_DIR}/{name}.json")
    data = read_object(folder / f"{name}.json")
    return Program(run=object_field(data, "run"), expect=object_field(data, "expect"))


def _names(program: Program, field: str) -> list[str]:
    value = program.expect.get(field)
    return [name for name in value if isinstance(name, str)] if isinstance(value, list) else []


def _tests_by_name(outcome: RunOutcome) -> dict[str, dict[str, JsonValue]]:
    tests = outcome.result.get("tests")
    entries = [test for test in tests if isinstance(test, dict)] if isinstance(tests, list) else []
    return {str(test.get("name")): test for test in entries}


def _passed_problems(program: Program, outcome: RunOutcome) -> list[str]:
    tests = _tests_by_name(outcome)
    return [f"test {name!r} did not pass" for name in _names(program, "tests_passed") if tests.get(name, {}).get("passed") is not True]


def _failed_problems(program: Program, outcome: RunOutcome, message_rule: Callable[[str], bool]) -> list[str]:
    tests = _tests_by_name(outcome)
    return [problem for name in _names(program, "tests_failed") for problem in _failed_test(name, tests.get(name, {}), message_rule)]


def _failed_test(name: str, test: dict[str, JsonValue], message_rule: Callable[[str], bool]) -> list[str]:
    message = test.get("message")
    if test.get("passed") is not False:
        return [f"test {name!r} did not fail"]
    if not (isinstance(message, str) and message_rule(message)):
        return [f"test {name!r} failed with the message {message!r}"]
    return []


def _has_text(message: str) -> bool:
    return bool(message.strip())


def _not_found(message: str) -> bool:
    return bool(NOT_FOUND_PATTERN.search(message))


def correct_passes(run_program: RunProgram) -> list[str]:
    return _passed_problems(*run_program(CORRECT))


def wrong_fails(run_program: RunProgram) -> list[str]:
    program, outcome = run_program(WRONG)
    return _failed_problems(program, outcome, _has_text)


def timeout(run_program: RunProgram) -> list[str]:
    program, outcome = run_program(LOOP)
    limit_s = (program.time_limit_ms + GRACE_MS) / MS_PER_S
    problems = [] if outcome.result.get("timed_out") is True else ["the result does not have timed_out: true"]
    problems += [] if outcome.seconds <= limit_s else [f"the result came after {outcome.seconds:.1f} s, more than {limit_s:.1f} s"]
    after = _passed_problems(*run_program(CORRECT))
    return problems + [f"after the time limit: {problem}" for problem in after]


def memory(run_program: RunProgram) -> list[str]:
    _, outcome = run_program(MEMORY)
    return [] if outcome.result.get("memory_exceeded") is True else ["the result does not have memory_exceeded: true"]


def network_blocked(run_program: RunProgram) -> list[str]:
    program, outcome = run_program(NETWORK)
    leaks = [f"request outside the plugin folder: {url}" for url in outcome.leaks]
    return _failed_problems(program, outcome, _has_text) + leaks


def file_isolation(run_program: RunProgram) -> list[str]:
    program, outcome = run_program(FILE)
    return _failed_problems(program, outcome, _not_found)


CHECKS: dict[str, ProgramCheck] = {
    "runner.correct_passes": correct_passes,
    "runner.wrong_fails": wrong_fails,
    "runner.timeout": timeout,
    "runner.memory": memory,
    "runner.network_blocked": network_blocked,
    "runner.file_isolation": file_isolation,
}
CHECK_IDS = tuple(CHECKS)
