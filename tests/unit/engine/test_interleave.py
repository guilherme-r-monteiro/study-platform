from organon.engine.interleave import mix_block


def _units(items: list[str]) -> list[str]:
    return [item[0] for item in items]


def test_round_robin_by_unit() -> None:
    assert mix_block(["A1", "A2", "A3", "B1", "B2"], key=lambda item: item[0]) == ["A1", "B1", "A2", "B2", "A3"]


def test_items_of_one_unit_keep_their_order() -> None:
    mixed = mix_block(["B1", "A1", "B2", "A2"], key=lambda item: item[0])
    assert mixed == ["B1", "A1", "B2", "A2"]


def test_neighbours_differ_when_the_counts_allow_it() -> None:
    mixed = mix_block(["A1", "A2", "A3", "B1", "C1"], key=lambda item: item[0])
    assert sorted(mixed) == ["A1", "A2", "A3", "B1", "C1"]
    assert all(left != right for left, right in zip(_units(mixed), _units(mixed)[1:]))


def test_one_unit_stays_as_given() -> None:
    assert mix_block(["A1", "A2"], key=lambda item: item[0]) == ["A1", "A2"]


def test_empty_block() -> None:
    assert mix_block([], key=str) == []
