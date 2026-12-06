from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class CheckStatus(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"


class CheckGroup(StrEnum):
    PACKAGE = "package"
    SCHEMAS = "schemas"
    GRADE = "grade"
    CHECKS = "checks"
    FRAME = "frame"
    RUNNER = "runner"
    INGESTOR = "ingestor"
    AUDIO = "audio"
    WORKER = "worker"


class CheckResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    group: CheckGroup
    status: CheckStatus
    message: str


class Report(BaseModel):
    model_config = ConfigDict(frozen=True)

    plugin_id: str
    version: str
    kind: str
    contract: str
    checks: list[CheckResult]
    passed: bool


def check_result(check_id: str, problems: list[str], passed_message: str = "ok") -> CheckResult:
    group = CheckGroup(check_id.split(".", 1)[0])
    if problems:
        return CheckResult(id=check_id, group=group, status=CheckStatus.FAILED, message="; ".join(problems))
    return CheckResult(id=check_id, group=group, status=CheckStatus.PASSED, message=passed_message)


def skipped(check_id: str, message: str) -> CheckResult:
    return CheckResult(id=check_id, group=CheckGroup(check_id.split(".", 1)[0]), status=CheckStatus.SKIPPED, message=message)


def make_report(plugin_id: str, version: str, kind: str, contract: str, checks: list[CheckResult]) -> Report:
    passed = all(check.status != CheckStatus.FAILED for check in checks)
    return Report(plugin_id=plugin_id, version=version, kind=kind, contract=contract, checks=checks, passed=passed)
