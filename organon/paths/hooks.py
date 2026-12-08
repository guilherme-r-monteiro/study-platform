import sqlite3


def after_new_version(conn: sqlite3.Connection, path_id: str, version: int, unit_ids: list[str]) -> None:
    return None
