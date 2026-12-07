import hashlib
import json
import secrets
import unicodedata
from dataclasses import dataclass, replace

from organon.corpus.structure import Locator, Node, UnitTree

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


def passage_id(text: str, locator: Locator) -> str:
    material = normalized_text(text) + HASH_SEPARATOR + canonical_json(locator)
    return (
        PASSAGE_ID_PREFIX
        + hashlib.sha256(material.encode("utf-8")).hexdigest()[:PASSAGE_ID_HEX]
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
