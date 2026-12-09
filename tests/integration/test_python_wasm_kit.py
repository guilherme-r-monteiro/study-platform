from hashlib import sha256
from pathlib import Path

from organon.kit.report import CheckStatus
from organon.kit.runner import run_checks
from organon.plugins.files import BUILTIN_PLUGINS_DIR, REPOSITORY_ROOT

RUNNER_FOLDER = BUILTIN_PLUGINS_DIR / "python-wasm"
PYODIDE_FOLDER = RUNNER_FOLDER / "frame" / "pyodide"
HASH_FILE = REPOSITORY_ROOT / "tools" / "vendor" / "pyodide-314.0.8.sha256"
BROWSER_GROUPS = ("runner", "frame")
RUNNER_CHECK_COUNT = 6
FRAME_CHECK_COUNT = 4


def _pinned_hashes(hash_file: Path) -> dict[str, str]:
    lines = [line.split() for line in hash_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {name: digest for digest, name in lines}


def test_kit_check_passes_with_every_runner_check() -> None:
    report = run_checks(RUNNER_FOLDER)
    browser_checks = [check for check in report.checks if check.group in BROWSER_GROUPS]
    assert len([check for check in browser_checks if check.group == "runner"]) == RUNNER_CHECK_COUNT
    assert len([check for check in browser_checks if check.group == "frame"]) == FRAME_CHECK_COUNT
    assert [(check.id, check.message) for check in browser_checks if check.status != CheckStatus.PASSED] == []
    assert report.passed


def test_vendored_files_match_hashes() -> None:
    pinned = _pinned_hashes(HASH_FILE)
    vendored = {path.name: sha256(path.read_bytes()).hexdigest() for path in PYODIDE_FOLDER.iterdir() if path.is_file()}
    assert pinned
    assert vendored == pinned
