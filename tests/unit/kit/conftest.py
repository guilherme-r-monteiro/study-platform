from pathlib import Path

import pytest

from kit_helpers import copy_template


@pytest.fixture
def item_type(tmp_path: Path) -> Path:
    return copy_template("item-type", tmp_path)


@pytest.fixture
def ingestor(tmp_path: Path) -> Path:
    return copy_template("ingestor", tmp_path)


@pytest.fixture
def audio_grader(tmp_path: Path) -> Path:
    return copy_template("audio-grader", tmp_path)
