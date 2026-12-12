import sqlite3
from dataclasses import dataclass
from enum import StrEnum


class PartKind(StrEnum):
    PATH = "path"
    PARENT = "parent"
    UNIT = "unit"


@dataclass(frozen=True)
class Part:
    part_id: str
    kind: PartKind
    title: str
    unit_ids: tuple[str, ...]


UNIT_SQL = """
SELECT pu.unit_id, u.title, u.parent_id, parent.title AS parent_title
FROM path p
JOIN path_unit pu ON pu.path_id = p.id AND pu.version = p.current_version
JOIN unit u ON u.id = pu.unit_id
LEFT JOIN unit parent ON parent.id = u.parent_id
WHERE p.id = ?
ORDER BY pu.ordinal
"""


def path_parts(conn: sqlite3.Connection, path_id: str) -> list[Part]:
    rows = conn.execute(UNIT_SQL, (path_id,)).fetchall()
    title = conn.execute("SELECT title FROM path WHERE id = ?", (path_id,)).fetchone()["title"]
    parents: dict[str, tuple[str, list[str]]] = {}
    for row in rows:
        if row["parent_id"]:
            parents.setdefault(row["parent_id"], (row["parent_title"], []))[1].append(row["unit_id"])
    return [
        Part(path_id, PartKind.PATH, title, tuple(row["unit_id"] for row in rows)),
        *(Part(parent_id, PartKind.PARENT, name, tuple(ids)) for parent_id, (name, ids) in parents.items()),
        *(Part(row["unit_id"], PartKind.UNIT, row["title"], (row["unit_id"],)) for row in rows),
    ]
