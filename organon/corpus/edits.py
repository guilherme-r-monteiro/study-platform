import json
import secrets
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import StrEnum

from pydantic import BaseModel, Field, JsonValue

from organon import clock
from organon.corpus.size_rules import merge_nodes
from organon.corpus.stable_ids import new_unit_id, passage_id
from organon.corpus.structure import IngestWarning, Node, StructureOrigin, UnitTree
from organon.corpus.unit_store import live_unit, load_tree, write_tree
from organon.errors import ErrorCode, Invalid, NotFound

EDIT_ID_PREFIX = "e-"
EDIT_ID_BYTES = 5
AGENT_AUTHOR = "agent"
NOT_APPLIED_WARNING = "edit_not_applied"
SPLIT_PARTS = 2

IdMap = list[tuple[str, tuple[str, ...]]]
Siblings = list[Node]


class EditOp(StrEnum):
    SPLIT = "split"
    MERGE = "merge"
    RENAME = "rename"
    MOVE = "move"


class SplitArgs(BaseModel):
    unit_id: str
    at_passage_id: str
    titles: list[str] = Field(min_length=SPLIT_PARTS, max_length=SPLIT_PARTS)


class MergeArgs(BaseModel):
    unit_ids: list[str] = Field(min_length=2)
    title: str = Field(min_length=1)


class RenameArgs(BaseModel):
    unit_id: str
    title: str = Field(min_length=1)


class MoveArgs(BaseModel):
    unit_id: str
    new_parent_id: str | None
    ordinal: int = Field(ge=0)


ARGS_MODELS: dict[EditOp, type[BaseModel]] = {
    EditOp.SPLIT: SplitArgs,
    EditOp.MERGE: MergeArgs,
    EditOp.RENAME: RenameArgs,
    EditOp.MOVE: MoveArgs,
}
NEW_ID_COUNT: dict[EditOp, int] = {
    EditOp.SPLIT: SPLIT_PARTS,
    EditOp.MERGE: 1,
    EditOp.RENAME: 0,
    EditOp.MOVE: 0,
}


@dataclass(frozen=True)
class UnitEditRow:
    edit_id: str
    op: EditOp
    args: dict[str, JsonValue]
    new_ids: tuple[str, ...]
    at: str


@dataclass(frozen=True)
class Located:
    parent_id: str | None
    index: int
    node: Node


class MapEntry(BaseModel):
    old_id: str
    new_ids: list[str]


class EditStructureOut(BaseModel):
    edit_id: str
    new_unit_ids: list[str]
    map: list[MapEntry]


def _invalid(message: str) -> Invalid:
    return Invalid(ErrorCode.INVALID_EDIT, message, "args")


def _find(
    siblings: tuple[Node, ...], unit_id: str, parent_id: str | None = None
) -> Located | None:
    for index, node in enumerate(siblings):
        if node.unit_id == unit_id:
            return Located(parent_id, index, node)
        found = _find(node.children, unit_id, node.unit_id)
        if found is not None:
            return found
    return None


def _locate(tree: UnitTree, unit_id: str) -> Located:
    found = _find(tree.roots, unit_id)
    if found is None:
        raise NotFound(ErrorCode.UNKNOWN_UNIT, f"no unit {unit_id}", "unit_id")
    return found


def _rewrite(
    siblings: tuple[Node, ...],
    parent_id: str | None,
    change: Callable[[Siblings], Siblings],
) -> tuple[Node, ...]:
    if parent_id is None:
        return tuple(change(list(siblings)))
    return tuple(
        replace(node, children=_rewrite_child(node, parent_id, change))
        for node in siblings
    )


def _rewrite_child(
    node: Node, parent_id: str, change: Callable[[Siblings], Siblings]
) -> tuple[Node, ...]:
    if node.unit_id == parent_id:
        return tuple(change(list(node.children)))
    return _rewrite(node.children, parent_id, change)


def _replace_at(
    tree: UnitTree, located: Located, nodes: list[Node], count: int = 1
) -> UnitTree:
    def change(siblings: Siblings) -> Siblings:
        return [*siblings[: located.index], *nodes, *siblings[located.index + count :]]

    return replace(tree, roots=_rewrite(tree.roots, located.parent_id, change))


def _split(
    tree: UnitTree, args: SplitArgs, new_ids: tuple[str, ...]
) -> tuple[UnitTree, IdMap]:
    located = _locate(tree, args.unit_id)
    node = located.node
    if not node.is_leaf:
        raise _invalid(f"unit {args.unit_id} is not a leaf; only a leaf can be split")
    ids = [passage_id(p.text, p.locator) for p in node.passages]
    if args.at_passage_id not in ids[1:]:
        raise _invalid(
            f"passage {args.at_passage_id} is not a passage of {args.unit_id} after its first one"
        )
    cut = ids.index(args.at_passage_id)
    first, second = node.passages[:cut], node.passages[cut:]
    parts = [
        replace(
            node,
            title=args.titles[0],
            structure_origin=StructureOrigin.MANUAL,
            locator_end=first[-1].locator,
            passages=first,
            unit_id=new_ids[0],
        ),
        replace(
            node,
            title=args.titles[1],
            structure_origin=StructureOrigin.MANUAL,
            locator_start=second[0].locator,
            passages=second,
            figures=(),
            unit_id=new_ids[1],
        ),
    ]
    return _replace_at(tree, located, parts), [(args.unit_id, new_ids)]


def _merge(
    tree: UnitTree, args: MergeArgs, new_ids: tuple[str, ...]
) -> tuple[UnitTree, IdMap]:
    found = [_locate(tree, unit_id) for unit_id in args.unit_ids]
    first = found[0]
    consecutive = all(
        item.parent_id == first.parent_id and item.index == first.index + offset
        for offset, item in enumerate(found)
    )
    if not consecutive:
        raise _invalid(
            "merge takes sibling units under one parent, next to each other, in reading order"
        )
    if len({item.node.is_leaf for item in found}) > 1:
        raise _invalid("merge takes only leaf units or only parent units")
    merged = replace(
        merge_nodes([item.node for item in found], args.title),
        structure_origin=StructureOrigin.MANUAL,
        unit_id=new_ids[0],
    )
    return _replace_at(tree, first, [merged], len(found)), [
        (unit_id, new_ids) for unit_id in args.unit_ids
    ]


def _rename(tree: UnitTree, args: RenameArgs) -> tuple[UnitTree, IdMap]:
    located = _locate(tree, args.unit_id)
    return _replace_at(tree, located, [replace(located.node, title=args.title)]), [
        (args.unit_id, (args.unit_id,))
    ]


def _check_move(tree: UnitTree, args: MoveArgs, located: Located) -> None:
    if args.new_parent_id is not None:
        if _find((located.node,), args.new_parent_id) is not None:
            raise _invalid(
                "a unit cannot move under itself or under one of its children"
            )
        if _locate(tree, args.new_parent_id).node.is_leaf:
            raise _invalid(
                f"unit {args.new_parent_id} is a leaf; it cannot take child units"
            )
    if (
        located.parent_id is not None
        and len(_locate(tree, located.parent_id).node.children) == 1
    ):
        raise _invalid(f"unit {located.parent_id} would have no child unit left")


def _move(tree: UnitTree, args: MoveArgs) -> tuple[UnitTree, IdMap]:
    located = _locate(tree, args.unit_id)
    _check_move(tree, args, located)
    removed = _replace_at(tree, located, [])

    def insert(siblings: Siblings) -> Siblings:
        position = min(args.ordinal, len(siblings))
        return [*siblings[:position], located.node, *siblings[position:]]

    moved = replace(removed, roots=_rewrite(removed.roots, args.new_parent_id, insert))
    return moved, [(args.unit_id, (args.unit_id,))]


def apply_edit(tree: UnitTree, edit: UnitEditRow) -> tuple[UnitTree, IdMap]:
    if edit.op == EditOp.SPLIT:
        return _split(tree, SplitArgs.model_validate(edit.args), edit.new_ids)
    if edit.op == EditOp.MERGE:
        return _merge(tree, MergeArgs.model_validate(edit.args), edit.new_ids)
    if edit.op == EditOp.RENAME:
        return _rename(tree, RenameArgs.model_validate(edit.args))
    return _move(tree, MoveArgs.model_validate(edit.args))


def _aliases(edits: list[UnitEditRow]) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for edit in edits:
        for old_id, new_ids in id_map_of(edit):
            if len(new_ids) == 1 and new_ids[0] != old_id:
                aliases[old_id] = new_ids[0]
    return aliases


def id_map_of(edit: UnitEditRow) -> IdMap:
    if edit.op == EditOp.MERGE:
        return [
            (unit_id, edit.new_ids)
            for unit_id in MergeArgs.model_validate(edit.args).unit_ids
        ]
    if edit.op == EditOp.SPLIT:
        return [(SplitArgs.model_validate(edit.args).unit_id, edit.new_ids)]
    unit_id = str(edit.args["unit_id"])
    return [(unit_id, (unit_id,))]


def _resolve(tree: UnitTree, unit_id: JsonValue, aliases: dict[str, str]) -> JsonValue:
    if not isinstance(unit_id, str):
        return unit_id
    seen = {unit_id}
    while (
        _find(tree.roots, unit_id) is None
        and unit_id in aliases
        and aliases[unit_id] not in seen
    ):
        unit_id = aliases[unit_id]
        seen.add(unit_id)
    return unit_id


def _resolved_args(
    tree: UnitTree, edit: UnitEditRow, aliases: dict[str, str]
) -> dict[str, JsonValue]:
    args = dict(edit.args)
    for name in ("unit_id", "new_parent_id"):
        if name in args:
            args[name] = _resolve(tree, args[name], aliases)
    unit_ids = args.get("unit_ids")
    if isinstance(unit_ids, list):
        args["unit_ids"] = [_resolve(tree, unit_id, aliases) for unit_id in unit_ids]
    return args


def replay(tree: UnitTree, edits: list[UnitEditRow]) -> UnitTree:
    aliases = _aliases(edits)
    for edit in sorted(edits, key=lambda row: row.at):
        try:
            tree = apply_edit(
                tree, replace(edit, args=_resolved_args(tree, edit, aliases))
            )[0]
        except (Invalid, NotFound) as error:
            warning = IngestWarning(
                code=NOT_APPLIED_WARNING,
                message=f"edit {edit.edit_id} was not applied: {error.message}",
                locator=None,
            )
            tree = replace(tree, warnings=(*tree.warnings, warning))
    return tree


def load_edits(conn: sqlite3.Connection, source_id: str) -> list[UnitEditRow]:
    rows = conn.execute(
        "SELECT * FROM unit_edit WHERE source_id = ? ORDER BY at, rowid", (source_id,)
    ).fetchall()
    return [_edit_row(conn, row) for row in rows]


def _edit_row(conn: sqlite3.Connection, row: sqlite3.Row) -> UnitEditRow:
    op = EditOp(row["op"])
    args = json.loads(row["args_json"])
    new_ids = (
        tuple(
            r["new_id"]
            for r in conn.execute(
                "SELECT new_id FROM unit_id_map WHERE edit_id = ? ORDER BY rowid",
                (row["id"],),
            )
        )
        if NEW_ID_COUNT[op]
        else ()
    )
    unique_new_ids = tuple(dict.fromkeys(new_ids))
    return UnitEditRow(
        edit_id=row["id"], op=op, args=args, new_ids=unique_new_ids, at=row["at"]
    )


def new_edit(op: EditOp, args: dict[str, JsonValue]) -> UnitEditRow:
    validated = ARGS_MODELS[op].model_validate(args).model_dump()
    return UnitEditRow(
        edit_id=EDIT_ID_PREFIX + secrets.token_hex(EDIT_ID_BYTES),
        op=op,
        args=validated,
        new_ids=tuple(new_unit_id() for _ in range(NEW_ID_COUNT[op])),
        at=clock.now().isoformat(),
    )


def store_edit(
    conn: sqlite3.Connection,
    source_id: str,
    edit: UnitEditRow,
    reason: str,
    id_map: IdMap,
) -> None:
    conn.execute(
        "INSERT INTO unit_edit (id, source_id, op, args_json, reason, author, at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            edit.edit_id,
            source_id,
            edit.op,
            json.dumps(edit.args, ensure_ascii=False),
            reason,
            AGENT_AUTHOR,
            edit.at,
        ),
    )
    conn.executemany(
        "INSERT OR IGNORE INTO unit_id_map (old_id, new_id, edit_id) VALUES (?, ?, ?)",
        [
            (old_id, new_id, edit.edit_id)
            for old_id, new_ids in id_map
            for new_id in new_ids
        ],
    )


def edit_output(edit: UnitEditRow, id_map: IdMap) -> EditStructureOut:
    new_unit_ids = list(edit.new_ids) or [id_map[0][0]]
    return EditStructureOut(
        edit_id=edit.edit_id,
        new_unit_ids=new_unit_ids,
        map=[
            MapEntry(old_id=old_id, new_ids=list(new_ids)) for old_id, new_ids in id_map
        ],
    )


def edit_structure(conn: sqlite3.Connection, op: EditOp, args: dict[str, JsonValue], reason: str) -> EditStructureOut:
    first_unit = MergeArgs.model_validate(args).unit_ids[0] if op == EditOp.MERGE else str(args.get("unit_id"))
    source_id = live_unit(conn, first_unit)["source_id"]
    edit = new_edit(op, args)
    tree, id_map = apply_edit(load_tree(conn, source_id), edit)
    write_tree(conn, source_id, tree)
    store_edit(conn, source_id, edit, reason, id_map)
    conn.commit()
    return edit_output(edit, id_map)
