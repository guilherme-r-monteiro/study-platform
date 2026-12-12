import shutil
from pathlib import Path

from organon.store.db import connect
from organon.store.migrations import MIGRATIONS_DIR, migrate

LAST = "0900_inputs_and_flags.sql"


def test_input_rebuild_keeps_rows_and_allows_written_inputs(tmp_path: Path) -> None:
    earlier = tmp_path / "earlier"
    shutil.copytree(MIGRATIONS_DIR, earlier, ignore=shutil.ignore_patterns(LAST, "__pycache__"))
    conn = connect(tmp_path / "subject.sqlite")
    migrate(conn, tmp_path, migrations_dir=earlier)
    conn.executescript(
        "INSERT INTO source (id, title, type, language, entered_at) VALUES ('s', 'S', 'text', 'es', 'x');"
        "INSERT INTO unit (id, source_id, ordinal, title, structure_origin, locator_start_json, locator_end_json,"
        " words, is_leaf) VALUES ('u', 's', 0, 'U', 'heading', '{}', '{}', 1, 1);"
        "INSERT INTO path (id, title) VALUES ('p', 'P');"
        "INSERT INTO item (id, path_id, unit_id, type_id, type_major, body_json, answer_json, media_json, origin,"
        " version, status, created_at) VALUES ('i', 'p', 'u', 'flashcard', 1, '{}', '{}', '[]', 'agent', 1, 'active', 'x');"
        "INSERT INTO input (id, item_id, unit_id, kind, context, content_json, started_at, seconds)"
        " VALUES ('in1', 'i', 'u', 'answer', 'review', '{}', 'x', 1);"
        "INSERT INTO grade (id, input_id, grader, score, rating, feedback, graded_at)"
        " VALUES ('g1', 'in1', 'rule', 1, 3, '', 'x');"
    )
    conn.commit()
    assert migrate(conn, tmp_path) == [LAST.removesuffix(".sql")]
    assert conn.execute("SELECT count(*) FROM input").fetchone()[0] == 1
    assert conn.execute("SELECT count(*) FROM grade").fetchone()[0] == 1
    conn.execute(
        "INSERT INTO input (id, item_id, unit_id, kind, context, content_json, started_at, seconds)"
        " VALUES ('in2', NULL, 'u', 'summary', 'practice', '{}', 'x', 1)"
    )
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    conn.close()
