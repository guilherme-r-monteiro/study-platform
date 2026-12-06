import shutil
from pathlib import Path

import pytest

from organon.devtools.trace import (
    COMPONENTS_FILE,
    STEPS_FOLDER,
    check,
    covers_of,
    split_cells,
    system_requirement_ids,
)

MINI = Path(__file__).parent / "fixtures" / "mini"
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
MINIMUM_REQUIREMENTS = 123
MINIMUM_COMPONENTS = 33


@pytest.fixture
def mini(tmp_path: Path) -> Path:
    target = tmp_path / "mini"
    shutil.copytree(MINI, target)
    return target


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


def test_mini_fixture_is_clean() -> None:
    report = check(MINI)
    assert report.problems() == {}
    assert (report.requirements, report.components, report.steps) == (3, 2, 2)


def test_requirement_without_component_is_reported(mini: Path) -> None:
    edit(mini / COMPONENTS_FILE, "| `SYS_STUDY_Beta` | `CMP_One` |\n", "")
    assert check(mini).requirement_without_component == ["SYS_STUDY_Beta"]


def test_component_without_requirement_is_reported(mini: Path) -> None:
    edit(mini / COMPONENTS_FILE, "| Second | `SYS_STUDY_Gamma` |", "| Second |  |")
    assert check(mini).component_without_requirement == ["CMP_Two"]


def test_requirement_without_step_val_is_reported(mini: Path) -> None:
    edit(mini / STEPS_FOLDER / "S01B-second.md", "  # covers: SYS_STUDY_Gamma\n", "  # covers: none\n")
    assert check(mini).requirement_without_step_val == ["SYS_STUDY_Gamma"]


def test_duplicate_val_id_is_reported(mini: Path) -> None:
    edit(mini / STEPS_FOLDER / "S01B-second.md", "VAL_DEV_S01B_2", "VAL_DEV_S01B_1")
    assert check(mini).duplicate_val_ids == ["VAL_DEV_S01B_1"]


def test_marks_after_ids_are_ignored(tmp_path: Path) -> None:
    requirements = tmp_path / "requirements.md"
    requirements.write_text("| `SYS_STUDY_X` (gap study) | text |\n", encoding="utf-8")
    assert system_requirement_ids(requirements) == ["SYS_STUDY_X"]
    assert covers_of("Scenario: VAL_DEV_A1_1 t\n  # covers: SYS_STUDY_X (gap study), none\n") == {
        "VAL_DEV_A1_1": {"SYS_STUDY_X"}
    }


def test_separator_inside_backticks_does_not_split() -> None:
    assert split_cells("| `a|b` | c |") == ["`a|b`", "c"]


def test_repository_trace_is_clean() -> None:
    report = check(REPOSITORY_ROOT)
    assert report.problems() == {}
    assert report.requirements >= MINIMUM_REQUIREMENTS
    assert report.components >= MINIMUM_COMPONENTS
