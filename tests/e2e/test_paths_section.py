from dataclasses import dataclass
from typing import Any

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.test_corpus_section import QUIJOTE, _add_source, _call, _new_subject, corpus_url  # noqa: F401

ACTIVE_PATH = "spanish-travel"
OTHER_PATH = "spanish-test"
WEEK = {day: 20 for day in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}


@dataclass(frozen=True)
class Seed:
    url: str
    subject_id: str
    source_id: str
    leaves: list[dict[str, Any]]

    def get_path(self, path_id: str = ACTIVE_PATH) -> dict[str, Any]:
        return _call(self.url, "get_path", {"subject_id": self.subject_id, "path_id": path_id})


def _leaves(units: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [leaf for unit in units for leaf in (_leaves(unit["children"]) if unit["children"] else [unit])]


def _put_path(url: str, subject_id: str, path_id: str, goal: str, units: list[str]) -> None:
    document = {
        "schema_version": 1,
        "id": path_id,
        "title": path_id,
        "goal": goal,
        "time_target": {"valid_from": "2026-12-01", "minutes": WEEK},
        "units": units,
    }
    _call(url, "put_path", {"subject_id": subject_id, "document": document})


def seed_paths(url: str) -> Seed:
    subject_id = _new_subject(url)
    source_id = _add_source(url, subject_id, "Quijote", file_path=str(QUIJOTE))
    outline = _call(url, "get_outline", {"subject_id": subject_id, "source_id": source_id})
    leaves = _leaves(outline["units"])
    _put_path(url, subject_id, ACTIVE_PATH, "travel", [leaves[1]["unit_id"], leaves[0]["unit_id"]])
    _put_path(url, subject_id, OTHER_PATH, "written test", [leaves[0]["unit_id"]])
    _call(url, "set_active_path", {"subject_id": subject_id, "path_id": ACTIVE_PATH})
    return Seed(url, subject_id, source_id, leaves)


@pytest.fixture
def seed(corpus_url: str) -> Seed:  # noqa: F811
    return seed_paths(corpus_url)


def _card(page: Page, path_id: str) -> Any:
    return page.locator(f"[data-testid=path-card][data-path-id={path_id}]")


def _open(page: Page, seed: Seed) -> None:
    page.goto(f"{seed.url}/#/paths")
    expect(page.get_by_test_id("minutes-mon")).to_have_value("20")


def test_lists_paths_with_goal_and_units(computer_page: Page, seed: Seed) -> None:
    _open(computer_page, seed)

    expect(computer_page.get_by_test_id("path-card")).to_have_count(2)
    expect(_card(computer_page, ACTIVE_PATH).get_by_test_id("path-goal")).to_have_text("travel")
    expect(_card(computer_page, OTHER_PATH).get_by_test_id("path-goal")).to_have_text("written test")
    expect(_card(computer_page, ACTIVE_PATH)).to_have_attribute("aria-current", "true")
    expect(_card(computer_page, ACTIVE_PATH).get_by_test_id("path-active")).to_have_text("Active")
    units = computer_page.get_by_test_id("path-unit")
    expect(units).to_have_count(2)
    expect(units.nth(0)).to_contain_text(seed.leaves[1]["title"])
    expect(units.nth(1)).to_contain_text(seed.leaves[0]["title"])

    _card(computer_page, OTHER_PATH).click()

    expect(units).to_have_count(1)
    expect(_card(computer_page, OTHER_PATH)).to_have_attribute("aria-current", "true")


def test_make_active_calls_api(phone_page: Page, seed: Seed) -> None:
    _open(phone_page, seed)

    _card(phone_page, OTHER_PATH).get_by_test_id("make-active").tap()

    expect(_card(phone_page, OTHER_PATH).get_by_test_id("path-active")).to_be_visible()
    expect(_card(phone_page, ACTIVE_PATH).get_by_test_id("path-active")).to_have_count(0)
    paths = _call(seed.url, "list_paths", {"subject_id": seed.subject_id})["paths"]
    assert [path["path_id"] for path in paths if path["active"]] == [OTHER_PATH]


def test_save_settings_writes_time_target_and_voice(phone_page: Page, seed: Seed) -> None:
    _open(phone_page, seed)

    phone_page.get_by_test_id("deadline").fill("2027-03-01")
    phone_page.get_by_test_id("valid-from").fill("2026-12-07")
    phone_page.get_by_test_id("minutes-mon").fill("45")
    phone_page.get_by_test_id("voice").fill("em_alex")
    phone_page.get_by_test_id("voice-language").fill("es")
    phone_page.get_by_test_id("save-settings").tap()

    expect(phone_page.get_by_test_id("settings-status")).to_have_text("Saved")
    expect(_card(phone_page, ACTIVE_PATH)).to_contain_text("2027-03-01")
    stored = seed.get_path()
    assert stored["deadline"] == "2027-03-01"
    assert stored["voice"] == {"voice": "em_alex", "language": "es"}
    assert [t["minutes"]["mon"] for t in stored["time_target_history"] if t["valid_from"] == "2026-12-07"] == [45]


def test_unchanged_time_target_adds_no_history(computer_page: Page, seed: Seed) -> None:
    _open(computer_page, seed)

    computer_page.get_by_test_id("save-settings").click()

    expect(computer_page.get_by_test_id("settings-status")).to_have_text("Saved")
    assert len(seed.get_path()["time_target_history"]) == 1


def test_error_shows_next_to_field(computer_page: Page, seed: Seed) -> None:
    _open(computer_page, seed)

    computer_page.get_by_test_id("voice").fill("em_alex")
    computer_page.get_by_test_id("voice-language").fill("e")
    computer_page.get_by_test_id("save-settings").click()

    expect(computer_page.get_by_test_id("voice-language-error")).to_contain_text("at least 2 characters")
    expect(computer_page.get_by_test_id("settings-status")).not_to_have_text("Saved")
    assert seed.get_path()["voice"] is None
