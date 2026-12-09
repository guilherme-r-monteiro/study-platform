import json
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

from organon import clock
from organon.engine.grade.tool_checks import grade_tool_state
from organon.errors import ErrorCode, Invalid
from organon.kit.manifest import PluginKind
from organon.plugins.host import PluginHost
from organon.plugins.index_file import IndexEntry, PluginIndex, PluginOrigin, PluginState
from organon.plugins.workers import close_pool
from organon.settings import Settings

EXAMPLE = Path(__file__).resolve().parents[3] / "plugin-kit" / "examples" / "circuit-board"
STATES = EXAMPLE / "fixtures" / "states"
TOOL = "circuit-board@1"
CHECKS = [
    {"check": "led_lit", "part": "d1"},
    {"check": "probe_in_range", "probe": "d1", "quantity": "amperes", "min": 0.005, "max": 0.020},
]
SENT_AMPERES = 0.012


def _state(name: str) -> dict:
    return json.loads((STATES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def host(settings: Settings) -> Iterator[PluginHost]:
    shutil.copytree(EXAMPLE, settings.home / "plugins" / "circuit-board" / "1.0.0")
    PluginIndex(settings.home).put(
        IndexEntry(
            plugin_id="circuit-board",
            version="1.0.0",
            kind=PluginKind.TOOL,
            contract="tool@1",
            origin=PluginOrigin.INSTALLED,
            state=PluginState.CONFIRMED,
            server_parts=["worker/checks.py", "worker/solver.py"],
            license="Apache-2.0",
            content_sha256="0",
            installed_at=clock.now(),
        )
    )
    yield PluginHost(settings)
    close_pool(settings.home)


def test_worker_ignores_sent_probes(host: PluginHost, settings: Settings) -> None:
    tampered = _state("tampered")
    assert tampered["probes"]["d1"]["amperes"] == SENT_AMPERES
    result = grade_tool_state(host, TOOL, tampered, CHECKS, settings.home)
    assert result.score == 0.5
    assert result.feedback.splitlines()[1].startswith("✘")
    reply = host.call_worker("circuit-board", "1.0.0", "check", {"state": tampered, "checks": CHECKS}, timeout_s=5)
    assert reply["computed"]["d1"]["amperes"] != SENT_AMPERES
    assert [outcome["passed"] for outcome in reply["results"]] == [True, False]


def test_score_is_share_of_passed_checks(host: PluginHost, settings: Settings) -> None:
    scores = {name: grade_tool_state(host, TOOL, _state(name), CHECKS, settings.home).score for name in ("correct", "no-resistor", "open")}
    assert scores == {"correct": 1.0, "no-resistor": 0.5, "open": 0.0}


def test_feedback_has_one_line_per_check(host: PluginHost, settings: Settings) -> None:
    result = grade_tool_state(host, TOOL, _state("correct"), CHECKS, settings.home)
    assert [line[0] for line in result.feedback.splitlines()] == ["✔", "✔"]


def test_invalid_state_is_rejected(host: PluginHost, settings: Settings) -> None:
    with pytest.raises(Invalid) as caught:
        grade_tool_state(host, TOOL, {"wires": []}, CHECKS, settings.home)
    assert caught.value.code == ErrorCode.SCHEMA_VIOLATION
