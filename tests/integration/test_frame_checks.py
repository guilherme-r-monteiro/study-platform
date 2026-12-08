from pathlib import Path

import pytest

from organon.kit.manifest import PluginKind
from organon.kit.new import new_plugin
from organon.kit.report import CheckStatus, Report
from organon.kit.runner import run_checks

GET_STATE_LINE = "onGetState(() => ({ ...state }));"
READY_LINE = "ready(CONTRACT);"
RUNNER_CHECK_COUNT = 6


def _status(report: Report, check_id: str) -> CheckStatus:
    return next(check.status for check in report.checks if check.id == check_id)


def _tool_with(tmp_path: Path, old: str, new: str) -> Path:
    folder = new_plugin(PluginKind.TOOL, "t-tool", tmp_path)
    script = folder / "frame" / "main.js"
    source = script.read_text(encoding="utf-8")
    assert old in source
    script.write_text(source.replace(old, new), encoding="utf-8")
    return folder


def test_frame_that_fetches_fails_no_network(tmp_path: Path) -> None:
    folder = _tool_with(tmp_path, READY_LINE, 'fetch("https://example.org").catch(() => {});\n' + READY_LINE)
    report = run_checks(folder)
    assert _status(report, "frame.no_network") == CheckStatus.FAILED
    assert _status(report, "frame.ready_3s") == CheckStatus.PASSED


def test_slow_ready_fails(tmp_path: Path) -> None:
    folder = _tool_with(tmp_path, READY_LINE, "setTimeout(() => ready(CONTRACT), 4000);")
    assert _status(run_checks(folder), "frame.ready_3s") == CheckStatus.FAILED


def test_tool_state_round_trip(tmp_path: Path) -> None:
    folder = _tool_with(tmp_path, GET_STATE_LINE, "onGetState(() => ({ ...state, extra: 1 }));")
    report = run_checks(folder)
    assert _status(report, "frame.round_trip") == CheckStatus.FAILED
    assert _status(report, "frame.ready_3s") == CheckStatus.PASSED


@pytest.mark.parametrize("kind", [PluginKind.ITEM_TYPE, PluginKind.TOOL, PluginKind.RENDERER, PluginKind.CODE_RUNNER])
def test_each_frame_template_passes_frame_group(kind: PluginKind, tmp_path: Path) -> None:
    report = run_checks(new_plugin(kind, f"t-{kind.value}", tmp_path))
    frame_checks = [check for check in report.checks if check.group == "frame"]
    assert len(frame_checks) == 4
    assert [check for check in frame_checks if check.status != CheckStatus.PASSED] == []


def test_runner_template_passes_runner_group(tmp_path: Path) -> None:
    report = run_checks(new_plugin(PluginKind.CODE_RUNNER, "t-runner", tmp_path))
    runner_checks = [check for check in report.checks if check.group == "runner"]
    assert len(runner_checks) == RUNNER_CHECK_COUNT
    assert [check for check in runner_checks if check.status != CheckStatus.PASSED] == []
