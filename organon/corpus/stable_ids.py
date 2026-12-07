import hashlib
import json
import secrets
import unicodedata
from collections import Counter
from dataclasses import dataclass, replace

from organon.corpus.structure import Locator, Node, Passage, UnitTree

UNIT_ID_PREFIX = "u-"
UNIT_ID_HEX = 10
PASSAGE_ID_PREFIX = "p-"
PASSAGE_ID_HEX = 16
HASH_SEPARATOR = "\n"

UnitKey = tuple[tuple[str, ...], str, str]


@dataclass(frozen=True)
class UnitRow:
    unit_id: str
    title_path: tuple[str, ...]
    locator_start: Locator
    locator_end: Locator


def canonical_json(value: Locator) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def normalized_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def passage_id(source_id: str, text: str, locator: Locator, occurrence: int) -> str:
    material = HASH_SEPARATOR.join(
        (source_id, normalized_text(text), canonical_json(locator), str(occurrence))
    )
    return (
        PASSAGE_ID_PREFIX
        + hashlib.sha256(material.encode("utf-8")).hexdigest()[:PASSAGE_ID_HEX]
    )


def _identified(
    node: Node, source_id: str, seen: Counter[tuple[str, str]]
) -> Node:
    passages: list[Passage] = []
    for passage in node.passages:
        key = normalized_text(passage.text), canonical_json(passage.locator)
        new_id = passage_id(source_id, passage.text, passage.locator, seen[key])
        passages.append(replace(passage, passage_id=new_id))
        seen[key] += 1
    children = tuple(_identified(child, source_id, seen) for child in node.children)
    return replace(node, passages=tuple(passages), children=children)


def assign_passage_ids(tree: UnitTree, source_id: str) -> UnitTree:
    seen: Counter[tuple[str, str]] = Counter()
    return replace(
        tree, roots=tuple(_identified(root, source_id, seen) for root in tree.roots)
    )


def new_unit_id() -> str:
    return UNIT_ID_PREFIX + secrets.token_hex(UNIT_ID_HEX // 2)


def unit_key(
    title_path: tuple[str, ...], locator_start: Locator, locator_end: Locator
) -> UnitKey:
    return title_path, canonical_json(locator_start), canonical_json(locator_end)


def _assign(
    node: Node, parent_path: tuple[str, ...], free: dict[UnitKey, list[str]]
) -> Node:
    title_path = (*parent_path, node.title)
    candidates = free.get(
        unit_key(title_path, node.locator_start, node.locator_end), []
    )
    unit_id = candidates.pop(0) if candidates else new_unit_id()
    children = tuple(_assign(child, title_path, free) for child in node.children)
    return replace(node, unit_id=unit_id, children=children)


def assign_unit_ids(new: UnitTree, old: list[UnitRow]) -> UnitTree:
    free: dict[UnitKey, list[str]] = {}
    for row in old:
        free.setdefault(
            unit_key(row.title_path, row.locator_start, row.locator_end), []
        ).append(row.unit_id)
    return replace(new, roots=tuple(_assign(root, (), free) for root in new.roots))


def _rows(node: Node, parent_path: tuple[str, ...]) -> list[UnitRow]:
    title_path = (*parent_path, node.title)
    own = UnitRow(str(node.unit_id), title_path, node.locator_start, node.locator_end)
    return [own, *(row for child in node.children for row in _rows(child, title_path))]


def unit_rows(tree: UnitTree) -> list[UnitRow]:
    return [row for root in tree.roots for row in _rows(root, ())]
