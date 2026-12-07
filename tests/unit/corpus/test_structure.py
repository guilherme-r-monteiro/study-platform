from organon.corpus.structure import (
    CorpusParams,
    PassageLine,
    StructureOrigin,
    UnitLine,
    build_tree,
    fallback_ranges,
)
from corpus.corpus_helpers import passage


def unit(ref: str, parent_ref: str | None, ordinal: int, title: str, line: int) -> UnitLine:
    locator = {"line_start": line, "line_end": line}
    return UnitLine(
        ref=ref,
        parent_ref=parent_ref,
        ordinal=ordinal,
        title=title,
        structure_origin=StructureOrigin.HEADING,
        locator_start=locator,
        locator_end=locator,
    )


def text(unit_ref: str, ordinal: int, words: str, line: int) -> PassageLine:
    return PassageLine(unit_ref=unit_ref, ordinal=ordinal, text=words, locator={"line_start": line, "line_end": line}, ocr=False)


def test_tree_from_heading_lines() -> None:
    lines = [
        unit("c2", None, 1, "Chapter 2", 10),
        unit("c1", None, 0, "Chapter 1", 1),
        unit("s12", "c1", 1, "1.2", 5),
        unit("s11", "c1", 0, "1.1", 2),
        text("s11", 1, "second", 4),
        text("s11", 0, "first", 3),
        text("s12", 0, "third", 6),
        text("c2", 0, "fourth", 11),
    ]
    built = build_tree(lines)
    assert [root.title for root in built.roots] == ["Chapter 1", "Chapter 2"]
    assert [child.title for child in built.roots[0].children] == ["1.1", "1.2"]
    assert [p.text for p in built.roots[0].children[0].passages] == ["first", "second"]
    assert built.roots[1].is_leaf
    assert [leaf.title for leaf in built.leaves()] == ["1.1", "1.2", "Chapter 2"]


def test_fallback_ranges_cut_at_passage_ends() -> None:
    passages = tuple(passage(size, line) for line, size in enumerate([400, 400, 400, 300, 700, 100], start=1))
    ranges = fallback_ranges(passages, CorpusParams(leaf_max_words=1000))
    leaves = ranges.leaves()
    assert [leaf.words for leaf in leaves] == [800, 700, 800]
    assert all(leaf.words <= 1000 for leaf in leaves)
    assert all(leaf.structure_origin == StructureOrigin.PAGE_RANGE for leaf in leaves)
    assert [p for leaf in leaves for p in leaf.passages] == list(passages)
    assert [warning.code for warning in ranges.warnings] == ["structure_fallback_range"]
