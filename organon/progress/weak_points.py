import sqlite3

from pydantic import BaseModel

from organon.items.flag_filter import not_flagged

QUERY = (
    "SELECT i.item_id, SUM(g.rating = 1) AS wrong, COUNT(*) AS answered"
    " FROM input i JOIN grade g ON g.input_id = i.id JOIN item it ON it.id = i.item_id"
    " WHERE it.path_id = :path AND (:unit IS NULL OR i.unit_id = :unit)"
    " AND i.context IN ('review', 'test') AND g.grader <> 'agent' AND it.status = 'active'"
    " AND " + not_flagged("it.id") + " GROUP BY i.item_id HAVING wrong > 0"
    " ORDER BY wrong DESC, answered DESC, i.item_id LIMIT :limit"
)


class WeakPoint(BaseModel):
    item_id: str
    wrong: int
    answered: int


def weak_points(conn: sqlite3.Connection, path_id: str, unit_id: str | None, limit: int) -> list[WeakPoint]:
    rows = conn.execute(QUERY, {"path": path_id, "unit": unit_id, "limit": limit}).fetchall()
    return [WeakPoint(item_id=row["item_id"], wrong=row["wrong"], answered=row["answered"]) for row in rows]
