import sqlite3
from collections.abc import Callable

AfterIngestHook = Callable[[sqlite3.Connection, str], None]

AFTER_INGEST_HOOKS: list[AfterIngestHook] = []


def register_after_ingest(fn: AfterIngestHook) -> None:
    if fn not in AFTER_INGEST_HOOKS:
        AFTER_INGEST_HOOKS.append(fn)


def run_after_ingest(conn: sqlite3.Connection, source_id: str) -> None:
    for hook in list(AFTER_INGEST_HOOKS):
        hook(conn, source_id)
