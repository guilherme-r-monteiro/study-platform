from organon.errors import OrganonError
from organon.kit.manifest import Manifest
from organon.kit.report import CheckResult, check_result
from organon.plugins.worker_process import WorkerProcess
from organon.plugins.workers import MEMORY_LIMIT_BYTES, start_limited

HEALTH_TIMEOUT_S = 5.0
HEALTHY_REPLY = {"status": "ok"}


def open_worker(manifest: Manifest) -> WorkerProcess:
    return start_limited(manifest.folder, manifest.worker or "", MEMORY_LIMIT_BYTES)


def health(manifest: Manifest) -> CheckResult:
    worker = open_worker(manifest)
    try:
        reply = worker.call("health", {}, HEALTH_TIMEOUT_S)
    except OrganonError as error:
        worker.close()
        return check_result("worker.health", [f"health: {error.message}"])
    stopped = worker.close()
    problems = [] if reply == HEALTHY_REPLY else [f"health reply {reply} is not {HEALTHY_REPLY}"]
    problems += [] if stopped else ["the worker did not stop within 2 s after its standard input closed"]
    return check_result("worker.health", problems)


def run(manifest: Manifest) -> list[CheckResult]:
    return [health(manifest)]
