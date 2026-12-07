import json
import shutil
import sys
from pathlib import Path

import pytest

from organon import clock
from organon.errors import OrganonError
from organon.kit import KIT_ROOT
from organon.kit.manifest import PluginKind
from organon.plugins.index_file import IndexEntry, PluginIndex, PluginOrigin, PluginState
from organon.plugins.workers import WorkerPool

WORKER_SOURCE = """
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from organon_worker import register


def sleep(params):
    time.sleep(30)
    return {}


def allocate(params):
    return {"size": len(bytearray(2 * 1024**3))}


register("grade", sleep)
register("check", allocate)
"""


def _install_worker(home: Path, state: PluginState = PluginState.CONFIRMED) -> PluginIndex:
    folder = home / "plugins" / "slow" / "1.0.0"
    (folder / "worker").mkdir(parents=True)
    shutil.copy(KIT_ROOT / "lib" / "organon_worker.py", folder / "worker")
    (folder / "worker" / "main.py").write_text(WORKER_SOURCE, encoding="utf-8")
    (folder / "plugin.json").write_text(json.dumps({"worker": "worker/main.py"}), encoding="utf-8")
    index = PluginIndex(home)
    index.put(
        IndexEntry(
            plugin_id="slow",
            version="1.0.0",
            kind=PluginKind.TOOL,
            contract="tool@1",
            origin=PluginOrigin.INSTALLED,
            state=state,
            server_parts=["worker/main.py"],
            license="Apache-2.0",
            content_sha256="0",
            installed_at=clock.now(),
        )
    )
    return index


def test_time_out_restarts_worker(home: Path) -> None:
    pool = WorkerPool(_install_worker(home))
    with pytest.raises(OrganonError) as caught:
        pool.call("slow", "1.0.0", "grade", {}, 1.0)
    assert caught.value.code == "worker_timeout"
    assert pool.call("slow", "1.0.0", "health", {}) == {"status": "ok"}
    pool.close()


@pytest.mark.skipif(sys.platform != "linux", reason="RLIMIT_AS is tested on Linux")
def test_memory_limit_on_linux(home: Path) -> None:
    pool = WorkerPool(_install_worker(home))
    with pytest.raises(OrganonError):
        pool.call("slow", "1.0.0", "check", {}, 10.0)
    assert pool.call("slow", "1.0.0", "health", {}) == {"status": "ok"}
    pool.close()


def test_unconfirmed_plugin_never_starts(home: Path) -> None:
    pool = WorkerPool(_install_worker(home, PluginState.AWAITING_CONFIRMATION))
    with pytest.raises(OrganonError) as caught:
        pool.call("slow", "1.0.0", "health", {})
    assert caught.value.code == "plugin_not_confirmed"
