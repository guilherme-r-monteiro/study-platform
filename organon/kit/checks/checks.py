from organon.kit.manifest import Manifest
from organon.kit.report import CheckResult, skipped

CHECK_IDS = ("checks.fixtures_match",)
NEEDS_STEP = "needs step S02B"


def run(manifest: Manifest) -> list[CheckResult]:
    return [skipped(check_id, NEEDS_STEP) for check_id in CHECK_IDS]
