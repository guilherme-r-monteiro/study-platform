import os
import stat
import sys
from pathlib import Path

import pytest

KIT_DIR = Path(__file__).resolve().parents[2] / "tools" / "verify"


@pytest.fixture
def kit_dir() -> Path:
    return KIT_DIR


@pytest.fixture
def evidence(tmp_path: Path) -> Path:
    folder = tmp_path / "evidence"
    folder.mkdir()
    return folder


@pytest.fixture
def kit_env(tmp_path: Path, evidence: Path) -> dict[str, str]:
    env = dict(os.environ)
    env.update({"EVIDENCE": str(evidence), "WORK": str(tmp_path), "STEP": "F0", "BRANCH": "fm/organon-f0"})
    env["PATH"] = os.pathsep.join([str(KIT_DIR), str(Path(sys.executable).parent), env["PATH"]])
    return env


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for script in KIT_DIR.glob("*.sh"):
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
