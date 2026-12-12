import sqlite3
from typing import Any

import pytest
from fastapi.testclient import TestClient

from organon.engine.prebuild import prepared_entries
from organon.errors import Conflict
from organon.items import flags
from organon.items.flags import FlagAction, FlagState
from organon.settings import Settings
from organon.store.db import open_subject
from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID as SEEDED_PATH
from tests.integration.session_seeds import seed_session
from tests.unit.study_seed import PATH_ID, add_item


@pytest.fixture
def two_items(study_conn: sqlite3.Connection) -> sqlite3.Connection:
    add_item(study_conn, "i1", "u1")
    add_item(study_conn, "i2", "u1")
    return study_conn


def _prepared_ids(client: TestClient, settings: Settings, subject_id: str) -> tuple[list[str], list[str]]:
    call(client, "_test/prebuild", {"subject_id": subject_id, "path_id": SEEDED_PATH})
    conn = open_subject(settings.home, subject_id)
    try:
        row: Any = conn.execute("SELECT items_json FROM prepared_session WHERE device = 'computer'").fetchone()
    finally:
        conn.close()
    entries = prepared_entries(row["items_json"])
    return [e.item_id for e in entries.items], [e.item_id for e in entries.pretest]


def test_flagged_item_leaves_prepared_session(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_session(client)
    target = seeded.item_ids[2]
    items, pretest = _prepared_ids(client, test_settings, seeded.subject_id)
    assert target in items and target in pretest
    call(client, "flag_item", {"subject_id": seeded.subject_id, "item_id": target, "reason": "wrong option"})
    items, pretest = _prepared_ids(client, test_settings, seeded.subject_id)
    assert target not in items and target not in pretest
    assert seeded.item_ids[0] in items


def test_retired_action_retires_item(two_items: sqlite3.Connection) -> None:
    flag_id = flags.flag(two_items, "i1", "wrong")
    handled = flags.handle(two_items, flag_id, FlagAction.RETIRED, "removed")
    row = two_items.execute("SELECT status, retired_reason FROM item WHERE id = 'i1'").fetchone()
    assert (row["status"], row["retired_reason"]) == ("retired", "removed")
    assert handled.action == FlagAction.RETIRED and handled.handled_at is not None


def test_handled_flag_cannot_be_handled_again(two_items: sqlite3.Connection) -> None:
    flag_id = flags.flag(two_items, "i1", "wrong")
    flags.handle(two_items, flag_id, FlagAction.KEPT, "fine")
    with pytest.raises(Conflict) as raised:
        flags.handle(two_items, flag_id, FlagAction.FIXED, "again")
    assert raised.value.code == "flag_already_handled"


def test_open_flags_oldest_first_and_state_split(two_items: sqlite3.Connection) -> None:
    first = flags.flag(two_items, "i1", "a")
    second = flags.flag(two_items, "i2", "b")
    flags.handle(two_items, first, FlagAction.KEPT, "ok")
    assert [f.flag_id for f in flags.open_flags(two_items, PATH_ID)] == [second]
    assert [f.flag_id for f in flags.flags_in_state(two_items, PATH_ID, FlagState.HANDLED)] == [first]
