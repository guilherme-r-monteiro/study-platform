import sqlite3
from datetime import date

from organon.paths.service import WeekMinutes, current_time_target


def _rows(conn: sqlite3.Connection, valid_from: str, minutes: int) -> None:
    conn.executemany(
        "INSERT INTO time_target (path_id, weekday, minutes, valid_from) VALUES ('p', ?, ?, ?)",
        [(weekday, minutes, valid_from) for weekday in range(7)],
    )


def test_current_target_is_latest_valid_row(conn: sqlite3.Connection) -> None:
    _rows(conn, "2026-12-01", 30)
    _rows(conn, "2026-12-10", 45)
    before = current_time_target(conn, "p", date(2026, 12, 9))
    after = current_time_target(conn, "p", date(2026, 12, 10))
    assert before is not None and before.minutes == WeekMinutes.every_day(30)
    assert after is not None and after.minutes == WeekMinutes.every_day(45)
    assert current_time_target(conn, "p", date(2026, 11, 30)) is None
