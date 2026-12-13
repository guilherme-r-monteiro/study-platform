from organon.legacy.checksum import rows_checksum

ROWS = [
    {"id": "sessao:1", "started_at": "2026-11-01", "seconds": 1800, "score": 0.5},
    {"id": "sessao:2", "started_at": "2026-11-02", "seconds": None, "score": 1.0},
    {"id": "sessao:10", "started_at": "2026-11-03", "seconds": 60, "score": 0.0},
]


def test_same_rows_same_checksum() -> None:
    reordered = [dict(reversed(list(row.items()))) for row in reversed(ROWS)]
    assert rows_checksum(ROWS, "id") == rows_checksum(reordered, "id")


def test_one_changed_value_changes_checksum() -> None:
    changed = [*ROWS[:2], {**ROWS[2], "score": 0.25}]
    assert rows_checksum(ROWS, "id") != rows_checksum(changed, "id")
    assert rows_checksum(ROWS, "id") != rows_checksum([*ROWS[:2], {**ROWS[2], "seconds": 60.0}], "id")
