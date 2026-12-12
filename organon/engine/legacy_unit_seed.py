import sqlite3
from datetime import datetime

from organon.engine import scheduler
from organon.engine.recall_rating import recall_rating
from organon.engine.unit_recall import DEFAULT_RETENTION, save_card

LEGACY_PATH_ID = "legacy"
PERCENT_FROM = 1.0
PERCENT_DIVISOR = 100.0

CYCLES_SQL = (
    "SELECT e.day, e.recall, t.unit_id FROM pa_cycle_event e JOIN pa_topic_unit t ON t.topic = e.topic"
    " ORDER BY e.day, e.id, t.unit_id"
)


def normalized_recall(value: float) -> float:
    share = value / PERCENT_DIVISOR if value > PERCENT_FROM else value
    return min(max(share, 0.0), PERCENT_FROM)


def _event_time(day: str) -> datetime:
    parsed = datetime.fromisoformat(day)
    return parsed if parsed.tzinfo else parsed.astimezone()


def seed_from_cycles(conn: sqlite3.Connection) -> int:
    cards: dict[str, scheduler.CardState] = {}
    last_seen: dict[str, datetime] = {}
    for row in conn.execute(CYCLES_SQL).fetchall():
        at = _event_time(row["day"])
        unit_id = row["unit_id"]
        previous = cards.get(unit_id)
        rating = recall_rating(normalized_recall(row["recall"]))
        cards = {**cards, unit_id: scheduler.review(previous, rating, at, DEFAULT_RETENTION, None)}
        last_seen = {**last_seen, unit_id: at}
    for unit_id, state in cards.items():
        save_card(conn, LEGACY_PATH_ID, unit_id, state, last_seen[unit_id])
    return len(cards)
