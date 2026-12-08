import json
import shutil
import sys
from pathlib import Path

import pytest

from organon.kit import KIT_ROOT
from organon.kit.checks import worker as worker_checks
from organon.kit.manifest import load_manifest
from organon.kit.report import CheckStatus

ALLOCATE_AT_START = "bytearray(2 * 1024**3)"
SLEEP_AT_START = "import time\ntime.sleep(30)"


def _health_of(folder: Path, first_lines: str) -> CheckStatus:
    (folder / "worker").mkdir()
    shutil.copy(KIT_ROOT / "lib" / "organon_worker.py", folder / "worker")
    source = (
        f"{first_lines}\n"
        "import sys\n"
        "from pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).resolve().parent))\n"
        "from organon_worker import run\n"
        "run()\n"
    )
    (folder / "worker" / "main.py").write_text(source, encoding="utf-8")
    (folder / "plugin.json").write_text(json.dumps({"worker": "worker/main.py"}), encoding="utf-8")
    return worker_checks.health(load_manifest(folder)).status


def test_check_worker_starts_within_the_limits(tmp_path: Path) -> None:
    assert _health_of(tmp_path, "") == CheckStatus.PASSED


@pytest.mark.skipif(sys.platform != "linux", reason="RLIMIT_AS is tested on Linux")
def test_check_worker_has_the_memory_limit(tmp_path: Path) -> None:
    assert _health_of(tmp_path, ALLOCATE_AT_START) == CheckStatus.FAILED


def test_check_worker_has_a_time_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(worker_checks, "HEALTH_TIMEOUT_S", 0.5)
    assert _health_of(tmp_path, SLEEP_AT_START) == CheckStatus.FAILED
