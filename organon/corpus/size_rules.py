import math
from dataclasses import replace

from organon.corpus.structure import CorpusParams, Node, Passage, UnitTree

PART_TITLE = "{title} ({number}/{count})"


def _timed(node: Node) -> bool:
    return node.seconds is not None


def _size(node: Node) -> float:
    seconds = node.seconds
    return node.words if seconds is None else seconds


def _limits(node: Node, params: CorpusParams) -> tuple[float, float]:
    if _timed(node):
        return params.leaf_min_seconds, params.leaf_max_seconds
    return params.leaf_min_words, params.leaf_max_words


def _passage_size(passage: Passage, timed: bool) -> float:
    if timed:
        return passage.seconds or 0.0
    return passage.words


def _near_equal_groups(
    passages: tuple[Passage, ...], count: int, timed: bool
) -> list[tuple[Passage, ...]]:
    total = sum(_passage_size(p, timed) for p in passages)
    groups: list[tuple[Passage, ...]] = [()]
    done = 0.0
    for passage in passages:
        size = _passage_size(passage, timed)
        target = total * len(groups) / count
        closer_after_cut = abs(done - target) <= abs(done + size - target)
        if groups[-1] and len(groups) < count and closer_after_cut:
            groups.append(())
        groups[-1] = (*groups[-1], passage)
        done += size
    return groups


def _split_leaf(leaf: Node, params: CorpusParams) -> list[Node]:
    limit = _limits(leaf, params)[1]
    count = min(math.ceil(_size(leaf) / limit), len(leaf.passages))
    if count <= 1:
        return [leaf]
    groups = _near_equal_groups(leaf.passages, count, _timed(leaf))
    last = len(groups) - 1
    return [
        replace(
            leaf,
            title=PART_TITLE.format(
                title=leaf.title, number=index + 1, count=len(groups)
            ),
            locator_start=leaf.locator_start if index == 0 else group[0].locator,
            locator_end=leaf.locator_end if index == last else group[-1].locator,
            passages=group,
            figures=leaf.figures if index == 0 else (),
            unit_id=None,
        )
        for index, group in enumerate(groups)
    ]


def merge_nodes(nodes: list[Node], title: str | None = None) -> Node:
    first = nodes[0]
    return replace(
        first,
        title=first.title if title is None else title,
        locator_end=nodes[-1].locator_end,
        children=tuple(child for node in nodes for child in node.children),
        passages=tuple(passage for node in nodes for passage in node.passages),
        figures=tuple(figure for node in nodes for figure in node.figures),
        unit_id=None,
    )


def _is_small(node: Node, params: CorpusParams) -> bool:
    return node.is_leaf and _size(node) < _limits(node, params)[0]


def _merge_pair(siblings: list[Node], params: CorpusParams) -> list[Node] | None:
    if sum(node.is_leaf for node in siblings) <= 1:
        return None
    for index, node in enumerate(siblings):
        if not _is_small(node, params):
            continue
        following = siblings[index + 1] if index + 1 < len(siblings) else None
        previous = siblings[index - 1] if index > 0 else None
        if following is not None and following.is_leaf:
            return [
                *siblings[:index],
                merge_nodes([node, following]),
                *siblings[index + 2 :],
            ]
        if previous is not None and previous.is_leaf:
            return [*siblings[: index - 1], merge_nodes([previous, node]), *siblings[index + 1 :]]
    return None


def _merge_small(siblings: list[Node], params: CorpusParams) -> list[Node]:
    merged = _merge_pair(siblings, params)
    while merged is not None:
        siblings = merged
        merged = _merge_pair(siblings, params)
    return siblings


def _apply(siblings: tuple[Node, ...], params: CorpusParams) -> tuple[Node, ...]:
    shaped = [
        part
        for node in siblings
        for part in (
            _split_leaf(node, params)
            if node.is_leaf
            else [replace(node, children=_apply(node.children, params))]
        )
    ]
    return tuple(_merge_small(shaped, params))


def apply_size_rules(tree: UnitTree, params: CorpusParams) -> UnitTree:
    return replace(tree, roots=_apply(tree.roots, params))
