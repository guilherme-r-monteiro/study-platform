import json
import shutil
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from organon import clock
from organon.engine.grade.audio import AudioGraderFailed, grade_audio
from organon.kit import KIT_ROOT
from organon.kit.manifest import PluginKind
from organon.plugins.host import PluginHost
from organon.plugins.index_file import IndexEntry, PluginIndex, PluginOrigin, PluginState
from organon.plugins.workers import close_pool
from organon.settings import Settings

GRADER_ID = "stub-grader"
TIME_LIMIT_MS = 1000
REFERENCE = {"kind": "text", "text": "hola"}
WORKER_SOURCE = """
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from organon_worker import register


def invalid(params):
    return {"score": 2, "errors": []}


def slow(params):
    time.sleep(30)
    return {"score": 1, "errors": []}


BEHAVIOUR = (Path(__file__).resolve().parent.parent / "behaviour").read_text(encoding="utf-8")
register("audio_grade", {"invalid": invalid, "slow": slow}[BEHAVIOUR])
"""


def _install_grader(home: Path, behaviour: str) -> None:
    folder = home / "plugins" / GRADER_ID / "1.0.0"
    (folder / "worker").mkdir(parents=True)
    shutil.copy(KIT_ROOT / "lib" / "organon_worker.py", folder / "worker")
    (folder / "worker" / "main.py").write_text(WORKER_SOURCE, encoding="utf-8")
    manifest = {"worker": "worker/main.py", "kind_fields": {"limits": {"time_ms": TIME_LIMIT_MS}}}
    (folder / "plugin.json").write_text(json.dumps(manifest), encoding="utf-8")
    (folder / "behaviour").write_text(behaviour, encoding="utf-8")
    PluginIndex(home).put(
        IndexEntry(
            plugin_id=GRADER_ID,
            version="1.0.0",
            kind=PluginKind.AUDIO_GRADER,
            contract="audio-grader@1",
            origin=PluginOrigin.INSTALLED,
            state=PluginState.CONFIRMED,
            server_parts=["worker/main.py"],
            license="Apache-2.0",
            content_sha256="0",
            installed_at=clock.now(),
        )
    )


@pytest.fixture
def host(settings: Settings) -> Iterator[PluginHost]:
    yield PluginHost(settings)
    close_pool(settings.home)


def _grade(host: PluginHost, home: Path, behaviour: str) -> None:
    _install_grader(home, behaviour)
    grade_audio(host, f"{GRADER_ID}@1", home / "recording.wav", REFERENCE, {})


def test_invalid_result_is_typed_error(host: PluginHost, home: Path) -> None:
    with pytest.raises(AudioGraderFailed) as caught:
        _grade(host, home, "invalid")
    assert caught.value.code == "plugin_result_invalid"


def test_time_limit_stops_request(host: PluginHost, home: Path) -> None:
    started = time.monotonic()
    with pytest.raises(AudioGraderFailed) as caught:
        _grade(host, home, "slow")
    assert caught.value.code == "worker_timeout"
    assert time.monotonic() - started <= TIME_LIMIT_MS / 1000 + 1.0
