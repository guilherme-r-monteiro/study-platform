from datetime import UTC, datetime, timedelta

from organon.engine.session_builder import Candidate, Group, build_session

NOW = datetime(2026, 12, 7, 8, 0, tzinfo=UTC)
DAY_END = datetime(2026, 12, 8, 0, 0, tzinfo=UTC)
NO_SERVICES: frozenset[str] = frozenset()


def _new(item_id: str, unit_id: str = "u1", ordinal: int = 0, **changes: object) -> Candidate:
    values: dict[str, object] = {
        "item_id": item_id,
        "unit_id": unit_id,
        "unit_ordinal": ordinal,
        "created_at": NOW,
        "is_new": True,
        "due": None,
        "retrievability": None,
        "needs_devices": frozenset(),
        "needs_services": frozenset(),
        "unit_started": False,
    }
    return Candidate(**(values | changes))


def _due(item_id: str, retrievability: float) -> Candidate:
    return _new(item_id, is_new=False, due=NOW, retrievability=retrievability, unit_started=True)


def _ids(entries: list) -> list[str]:
    return [entry.item_id for entry in entries]


def test_phone_drops_wide_screen_items() -> None:
    candidates = [_new("a"), _new("wide", needs_devices=frozenset({"wide-screen"}))]
    assert _ids(build_session(candidates, "computer", [], DAY_END, 20, NO_SERVICES)) == ["a", "wide"]
    assert _ids(build_session(candidates, "phone", [], DAY_END, 20, NO_SERVICES)) == ["a"]


def test_missing_service_drops_item() -> None:
    candidates = [_new("a"), _new("speech", needs_services=frozenset({"whisper-model"}))]
    for device in ("phone", "computer"):
        assert _ids(build_session(candidates, device, [], DAY_END, 20, NO_SERVICES)) == ["a"]
    assert _ids(build_session(candidates, "computer", [], DAY_END, 20, frozenset({"whisper-model"}))) == [
        "a",
        "speech",
    ]


def test_due_reviews_lowest_retrievability_first() -> None:
    later = _new("later", is_new=False, due=DAY_END + timedelta(days=1), retrievability=0.1, unit_started=True)
    candidates = [_due("r9", 0.9), _due("r5", 0.5), _due("r7", 0.7), later]
    assert _ids(build_session(candidates, "computer", [], DAY_END, 20, NO_SERVICES)) == ["r5", "r7", "r9"]


def test_new_limit() -> None:
    candidates = [_new(f"n{index:02d}") for index in range(30)]
    entries = build_session(candidates, "computer", [], DAY_END, 20, NO_SERVICES)
    assert len(entries) == 20
    assert _ids(entries) == [f"n{index:02d}" for index in range(20)]


def test_items_created_at_the_same_time_keep_their_insertion_order() -> None:
    candidates = [_new("z-first"), _new("a-second"), _new("m-third")]
    entries = build_session(candidates, "computer", [], DAY_END, 20, NO_SERVICES)
    assert _ids(entries) == ["z-first", "a-second", "m-third"]


def test_agent_items_of_started_units_before_new_units() -> None:
    candidates = [_new("fresh", "u0", 0), _new("agent", "u1", 1, unit_started=True), _due("review", 0.5)]
    entries = build_session(candidates, "computer", [], DAY_END, 20, NO_SERVICES)
    assert _ids(entries) == ["review", "agent", "fresh"]
    assert [entry.is_new for entry in entries] == [False, True, True]


def test_confusable_block_round_robin() -> None:
    candidates = [*(_new(f"a{index}", "u1", 0) for index in range(4)), _new("b0", "u2", 1)]
    group = Group(group_id="past", kind="confusable", member_kind="unit", members=("u1", "u2"))
    grouped = build_session(candidates, "computer", [group], DAY_END, 20, NO_SERVICES)
    plain = build_session(candidates, "computer", [], DAY_END, 20, NO_SERVICES)
    assert [entry.unit_id for entry in grouped] == ["u1", "u2", "u1", "u1", "u1"]
    assert [entry.unit_id for entry in plain] == ["u1", "u1", "u1", "u1", "u2"]
    assert _ids(grouped) == ["a0", "b0", "a1", "a2", "a3"]


def test_item_group_keeps_other_entries_in_place() -> None:
    candidates = [_new("x", "u0", 0), _new("y", "u1", 1), _new("z", "u2", 2), _new("w", "u3", 3)]
    group = Group(group_id="g", kind="confusable", member_kind="item", members=("w", "y"))
    assert _ids(build_session(candidates, "computer", [group], DAY_END, 20, NO_SERVICES)) == ["x", "w", "y", "z"]


def test_other_items_keep_order() -> None:
    candidates = [_new("x", "u0", 0), _new("a1", "u1", 1), _new("y", "u0", 2), _new("a2", "u1", 3), _new("b1", "u2", 4)]
    group = Group(group_id="g", kind="skill", member_kind="item", members=("a1", "a2", "b1"))
    entries = build_session(candidates, "computer", [group], DAY_END, 20, NO_SERVICES)
    assert _ids(entries) == ["x", "a1", "b1", "a2", "y"]


def test_skill_block_is_contiguous_and_alternates_units() -> None:
    candidates = [_new("a1", "u1", 0), _new("a2", "u1", 1), _new("b1", "u2", 2), _new("b2", "u2", 3), _new("z", "u3", 4)]
    group = Group(group_id="g", kind="skill", member_kind="item", members=("a1", "a2", "b1", "b2"))
    entries = build_session(candidates, "computer", [group], DAY_END, 20, NO_SERVICES)
    assert _ids(entries) == ["a1", "b1", "a2", "b2", "z"]
    assert [entry.unit_id for entry in entries[:4]] == ["u1", "u2", "u1", "u2"]
