from organon.kit.manifest import Manifest
from organon.kit.report import CheckResult, skipped

CHECK_IDS = ("frame.ready_3s", "frame.round_trip", "frame.no_network", "frame.fits_360")
NEEDS_STEP = "needs step S02C"


def run(manifest: Manifest) -> list[CheckResult]:
    return [skipped(check_id, NEEDS_STEP) for check_id in CHECK_IDS]
