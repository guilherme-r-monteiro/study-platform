import shutil
from pathlib import Path

import pytest

from organon.kit import KIT_ROOT, TEMPLATES_DIR
from organon.plugins import worker_process
from organon.plugins.worker_process import ALLOWED_ENV_KEYS, WorkerError, WorkerProcess, WorkerTimeout

PYTHON_LOCALE_COERCION_KEYS = frozenset({"LC_CTYPE"})

STUB_WORKER = """
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from organon_worker import register, report_progress


def environ_keys(params):
    return {"keys": sorted(os.environ)}


def sleep(params):
    time.sleep(params["seconds"])
    return {}


def batches(params):
    for done in params["done"]:
        time.sleep(0.4)
        report_progress(done, len(params["done"]))
    return {}


def fail(params):
    raise ValueError("bad input")


register("environ", environ_keys)
register("sleep", sleep)
register("fail", fail)
register("batches", batches)
"""


@pytest.fixture
def stub_dir(tmp_path: Path) -> Path:
    shutil.copy(KIT_ROOT / "lib" / "organon_worker.py", tmp_path / "organon_worker.py")
    (tmp_path / "main.py").write_text(STUB_WORKER, encoding="utf-8")
    return tmp_path


def test_health_and_close() -> None:
    worker = WorkerProcess(TEMPLATES_DIR / "ingestor", "worker/main.py")
    assert worker.call("health", {}, 5.0) == {"status": "ok"}
    assert worker.close() is True
    assert worker.running is False


def test_timeout_kills_process(stub_dir: Path) -> None:
    worker = WorkerProcess(stub_dir, "main.py")
    with pytest.raises(WorkerTimeout):
        worker.call("sleep", {"seconds": 10}, 1.0)
    assert worker.running is False


def test_clean_environment(stub_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ORGANON_SECRET_TOKEN", "x")
    worker = WorkerProcess(stub_dir, "main.py")
    keys = set(worker.call("environ", {}, 5.0)["keys"])
    worker.close()
    assert "ORGANON_PLUGIN_DIR" in keys
    assert keys - PYTHON_LOCALE_COERCION_KEYS <= ALLOWED_ENV_KEYS


def test_error_reply_raises_worker_error(stub_dir: Path) -> None:
    worker = WorkerProcess(stub_dir, "main.py")
    with pytest.raises(WorkerError) as raised:
        worker.call("fail", {}, 5.0)
    with pytest.raises(WorkerError) as unknown:
        worker.call("nothing", {}, 5.0)
    worker.close()
    assert raised.value.code == "method_failed"
    assert unknown.value.code == "unknown_method"


def test_progress_restarts_the_time_limit(stub_dir: Path) -> None:
    worker = WorkerProcess(stub_dir, "main.py")
    assert worker.call("batches", {"done": [1, 2, 3, 4, 5]}, 1.0) == {}
    worker.close()


def test_progress_that_does_not_advance_times_out(stub_dir: Path) -> None:
    worker = WorkerProcess(stub_dir, "main.py")
    with pytest.raises(WorkerTimeout):
        worker.call("batches", {"done": [1, 1, 1, 1, 1]}, 1.0)


def test_progress_never_passes_the_call_ceiling(stub_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(worker_process, "MAX_CALL_S", 1.0)
    worker = WorkerProcess(stub_dir, "main.py")
    with pytest.raises(WorkerTimeout):
        worker.call("batches", {"done": [1, 2, 3, 4, 5]}, 1.0)
