import sqlite3
from pathlib import Path
from typing import Any

from pydantic import JsonValue

from organon.engine.unit_recall import TRANSCRIBE_RECALL_JOB, require_recall
from organon.jobs.runner import ProgressReporter
from organon.settings import Settings
from organon.setup_models import models_dir
from organon.speech.transcriber import transcribe
from organon.store.db import subject_dir
from organon.store.registry_file import RegistryFile

__all__ = ["TRANSCRIBE_RECALL_JOB", "transcribe_recall_job"]


def _set_state(conn: sqlite3.Connection, recall_id: str, state: str, transcript: str | None = None) -> None:
    conn.execute("UPDATE recall SET transcript_state = ?, transcript = ? WHERE id = ?", (state, transcript, recall_id))
    conn.commit()


def transcribe_recall_job(settings: Settings, conn: sqlite3.Connection, args: Any, progress: ProgressReporter) -> JsonValue:
    recall_id = args["recall_id"]
    subject_id = args["subject_id"]
    row = require_recall(conn, recall_id)
    entry = RegistryFile(settings.home).find(subject_id)
    language = entry.language if entry else "und"
    audio = Path(subject_dir(settings.home, subject_id) / row["audio_path"])
    _set_state(conn, recall_id, "running")
    try:
        segments = transcribe(audio, language, models_dir(settings.home), settings.job_threads)
    except Exception:
        _set_state(conn, recall_id, "failed")
        raise
    text = " ".join(segment.text for segment in segments).strip()
    _set_state(conn, recall_id, "done", text)
    return {"recall_id": recall_id, "characters": len(text)}
