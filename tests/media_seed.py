import hashlib
import shutil
from pathlib import Path

from organon import clock
from organon.corpus.structure import Node, Passage, StructureOrigin, UnitTree
from organon.corpus.unit_store import write_tree
from organon.store.db import open_subject, subject_dir

AUDIO = Path(__file__).resolve().parent / "fixtures" / "corpus" / "es-quijote-90s.m4a"
START_S = 10.5
END_S = 40.5
LOCATOR = {"start_s": START_S, "end_s": END_S}


def seed_audio_leaf(home: Path, subject_id: str) -> str:
    digest = hashlib.sha256(AUDIO.read_bytes()).hexdigest()
    raw_path = f"files/raw/{digest}.m4a"
    shutil.copyfile(AUDIO, subject_dir(home, subject_id) / raw_path)
    leaf = Node(
        title="Quijote audio",
        structure_origin=StructureOrigin.TOPIC_CUT,
        locator_start=LOCATOR,
        locator_end=LOCATOR,
        children=(),
        passages=(Passage("En un lugar de la Mancha", LOCATOR, False, "p-audio"),),
        figures=(),
        unit_id="u-audio",
    )
    conn = open_subject(home, subject_id)
    try:
        conn.execute(
            "INSERT INTO source (id, title, type, language, entered_at, sha256, raw_path)"
            " VALUES ('src-audio', 'Quijote audio', 'audio', 'es', ?, ?, ?)",
            (clock.now().isoformat(), digest, raw_path),
        )
        write_tree(conn, "src-audio", UnitTree(roots=(leaf,)))
        conn.commit()
    finally:
        conn.close()
    return "u-audio"


def seed_file_source(home: Path, subject_id: str, source_id: str, path: Path, kind: str) -> str:
    relative = f"raw/{path.name}"
    folder = subject_dir(home, subject_id)
    shutil.copyfile(path, folder / "files" / relative)
    conn = open_subject(home, subject_id)
    try:
        conn.execute(
            "INSERT INTO source (id, title, type, language, entered_at, raw_path) VALUES (?, ?, ?, 'es', ?, ?)",
            (source_id, source_id, kind, clock.now().isoformat(), f"files/{relative}"),
        )
        conn.commit()
    finally:
        conn.close()
    return relative
