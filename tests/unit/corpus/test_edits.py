from organon.corpus.edits import EditOp, UnitEditRow, apply_edit, replay
from organon.corpus.stable_ids import assign_unit_ids, unit_rows
from organon.corpus.structure import UnitTree
from corpus.corpus_helpers import leaf, leaf_titles, parent, tree

AT = "2026-12-07T10:00:00+00:00"
LATER = "2026-12-07T10:05:00+00:00"


def detection() -> UnitTree:
    return tree(parent("Chapter 1", [leaf("1.1", [80], 2), leaf("1.2", [90], 5), leaf("1.3", [70], 8)]))


def ids_of(unit_tree: UnitTree) -> list[str]:
    return [str(node.unit_id) for node in unit_tree.leaves()]


def edit(op: EditOp, args: dict, new_ids: tuple[str, ...] = (), at: str = AT, edit_id: str = "e-1") -> UnitEditRow:
    return UnitEditRow(edit_id=edit_id, op=op, args=args, new_ids=new_ids, at=at)


def test_rename_keeps_id() -> None:
    detected = assign_unit_ids(detection(), [])
    first = ids_of(detected)[0]
    renamed, id_map = apply_edit(detected, edit(EditOp.RENAME, {"unit_id": first, "title": "Hidalgo"}))
    assert ids_of(renamed) == ids_of(detected)
    assert leaf_titles(renamed) == ["Hidalgo", "1.2", "1.3"]
    assert renamed.leaves()[0].passages == detected.leaves()[0].passages
    assert id_map == [(first, (first,))]


def test_merge_makes_new_id_and_map() -> None:
    detected = assign_unit_ids(detection(), [])
    _, second, third = ids_of(detected)
    merged, id_map = apply_edit(detected, edit(EditOp.MERGE, {"unit_ids": [second, third], "title": "Both"}, ("u-merged0001",)))
    assert leaf_titles(merged) == ["1.1", "Both"]
    assert ids_of(merged)[1] == "u-merged0001"
    assert merged.leaves()[1].words == 160
    assert id_map == [(second, ("u-merged0001",)), (third, ("u-merged0001",))]


def test_replay_after_new_detection() -> None:
    detected = assign_unit_ids(detection(), [])
    first, second, third = ids_of(detected)
    edits = [
        edit(EditOp.MERGE, {"unit_ids": [second, third], "title": "Both"}, ("u-merged0001",), LATER, "e-2"),
        edit(EditOp.RENAME, {"unit_id": first, "title": "Hidalgo"}),
    ]
    edited = replay(detected, edits)
    fresh = replay(assign_unit_ids(detection(), unit_rows(detected)), edits)
    assert leaf_titles(fresh) == leaf_titles(edited) == ["Hidalgo", "Both"]
    assert ids_of(fresh) == ids_of(edited) == [first, "u-merged0001"]
    assert fresh.warnings == ()


def test_missing_unit_gives_warning() -> None:
    detected = assign_unit_ids(detection(), [])
    replayed = replay(detected, [edit(EditOp.RENAME, {"unit_id": "u-0000000000", "title": "Gone"}, edit_id="e-9")])
    assert leaf_titles(replayed) == ["1.1", "1.2", "1.3"]
    assert [warning.code for warning in replayed.warnings] == ["edit_not_applied"]
    assert "e-9" in replayed.warnings[0].message
