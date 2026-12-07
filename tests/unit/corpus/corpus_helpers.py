from organon.corpus.structure import Node, Passage, StructureOrigin, UnitTree

WORD = "palabra"


def passage(words: int, line: int) -> Passage:
    return Passage(" ".join([WORD] * words), {"line_start": line, "line_end": line})


def leaf(title: str, sizes: list[int], first_line: int = 1, unit_id: str | None = None) -> Node:
    passages = tuple(passage(size, first_line + index) for index, size in enumerate(sizes))
    return Node(
        title=title,
        structure_origin=StructureOrigin.HEADING,
        locator_start={"line_start": first_line, "line_end": first_line},
        locator_end={"line_start": first_line + len(sizes), "line_end": first_line + len(sizes)},
        passages=passages,
        unit_id=unit_id,
    )


def parent(title: str, children: list[Node], unit_id: str | None = None) -> Node:
    return Node(
        title=title,
        structure_origin=StructureOrigin.HEADING,
        locator_start=children[0].locator_start,
        locator_end=children[-1].locator_end,
        children=tuple(children),
        unit_id=unit_id,
    )


def tree(*roots: Node) -> UnitTree:
    return UnitTree(roots=roots)


def leaf_titles(unit_tree: UnitTree) -> list[str]:
    return [node.title for node in unit_tree.leaves()]
