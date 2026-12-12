import json
import sqlite3
from typing import Any

from organon.items.variants import new_variant, render_variant


def next_variant(conn: sqlite3.Connection, item_id: str, template: dict[str, Any]) -> dict[str, Any]:
    stored = conn.execute("SELECT variant_json FROM input WHERE item_id = ? ORDER BY rowid", (item_id,)).fetchall()
    last = stored[-1]["variant_json"] if stored else None
    previous = None if last is None else json.loads(last)
    return new_variant(item_id, len(stored) + 1, template, previous)


def variants_for(conn: sqlite3.Connection, item_ids: list[str]) -> dict[str, dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, template_json FROM item WHERE template_json IS NOT NULL"
        " AND id IN (SELECT value FROM json_each(?))",
        (json.dumps(item_ids),),
    ).fetchall()
    return {row["id"]: next_variant(conn, row["id"], json.loads(row["template_json"])) for row in rows}


def rendered_form(
    body: dict[str, Any], answer: dict[str, Any], variant: dict[str, Any] | None
) -> tuple[dict[str, Any], dict[str, Any]]:
    if variant is None:
        return body, answer
    return render_variant(body, variant), render_variant(answer, variant)
