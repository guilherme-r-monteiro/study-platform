from organon.kit.manifest import Manifest
from organon.kit.report import CheckResult, skipped

CHECK_IDS = (
    "runner.correct_passes",
    "runner.wrong_fails",
    "runner.timeout",
    "runner.memory",
    "runner.network_blocked",
    "runner.file_isolation",
)
NEEDS_STEP = "needs step S02C"


def run(manifest: Manifest) -> list[CheckResult]:
    return [skipped(check_id, NEEDS_STEP) for check_id in CHECK_IDS]
