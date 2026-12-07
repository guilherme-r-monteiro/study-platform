from organon.corpus.stable_ids import assign_unit_ids, passage_id, unit_rows
from organon.corpus.structure import UnitTree
from corpus.corpus_helpers import leaf, parent, tree


def detection() -> UnitTree:
    return tree(parent("Chapter 1", [leaf("1.1", [50, 60], 2), leaf("1.2", [70], 10)]))


def test_same_title_path_and_span_keep_id() -> None:
    first = assign_unit_ids(detection(), [])
    second = assign_unit_ids(detection(), unit_rows(first))
    first_ids = [row.unit_id for row in unit_rows(first)]
    assert [row.unit_id for row in unit_rows(second)] == first_ids
    assert all(unit_id.startswith("u-") and len(unit_id) == 12 for unit_id in first_ids)
    moved = assign_unit_ids(tree(parent("Chapter 1", [leaf("1.1", [50, 60], 3), leaf("1.2", [70], 10)])), unit_rows(first))
    assert [row.unit_id for row in unit_rows(moved)][1] != first_ids[1]
    assert [row.unit_id for row in unit_rows(moved)][2] == first_ids[2]


def test_passage_id_is_stable_for_same_text_and_locator() -> None:
    locator = {"line_start": 3, "line_end": 4}
    same = passage_id("src-a", "En  un lugar\nde la Mancha ", {"line_end": 4, "line_start": 3}, 0)
    assert passage_id("src-a", "En un lugar de la Mancha", locator, 0) == same
    assert same.startswith("p-") and len(same) == 18
    assert passage_id("src-a", "En un lugar de la Mancha", {"line_start": 5, "line_end": 6}, 0) != same
    assert passage_id("src-b", "En un lugar de la Mancha", locator, 0) != same
    assert passage_id("src-a", "En un lugar de la Mancha", locator, 1) != same
