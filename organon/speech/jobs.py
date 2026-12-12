import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, JsonValue

from organon import clock
from organon.errors import ErrorCode, Invalid, NotFound
from organon.jobs.runner import ProgressReporter
from organon.settings import Settings
from organon.speech.cache import encode_m4a, speech_key, speech_path
from organon.speech.engine import load_engine
from organon.speech.text_prep import to_speech_text
from organon.speech.voices import primary_language, resolve_voice
from organon.store.db import subject_dir, subject_id_of
from organon.store.registry_file import RegistryFile

SPEECH_JOB = "speech"


class SpeechArgs(BaseModel):
    narration_id: str


class SpeechResult(BaseModel):
    speech_key: str
    seconds: float


@dataclass(frozen=True)
class SpeechPlan:
    narration_id: str
    text: str
    voice: str
    language: str
    key: str


def _narration(conn: sqlite3.Connection, narration_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM narration WHERE id = ?", (narration_id,)).fetchone()
    if row is None:
        raise NotFound(ErrorCode.UNKNOWN_NARRATION, f"no narration {narration_id}", "narration_id")
    return row


def _path_voice_row(conn: sqlite3.Connection, home: Path, narration: sqlite3.Row) -> sqlite3.Row | None:
    if narration["item_id"] is not None:
        return conn.execute(
            "SELECT p.voice, p.voice_language FROM item i JOIN path p ON p.id = i.path_id WHERE i.id = ?",
            (narration["item_id"],),
        ).fetchone()
    active = RegistryFile(home).active()
    if active is None or active.subject_id != subject_id_of(conn):
        return None
    return conn.execute("SELECT voice, voice_language FROM path WHERE id = ?", (active.path_id,)).fetchone()


def _subject_language(conn: sqlite3.Connection, home: Path) -> str:
    entry = RegistryFile(home).find(subject_id_of(conn))
    return entry.language if entry is not None else ""


def voice_of(conn: sqlite3.Connection, home: Path, narration: sqlite3.Row) -> tuple[str, str]:
    path_row = _path_voice_row(conn, home, narration)
    if path_row is not None and path_row["voice"] is not None:
        return path_row["voice"], path_row["voice_language"]
    language = _subject_language(conn, home)
    return resolve_voice(None, language), primary_language(language)


def plan_speech(conn: sqlite3.Connection, settings: Settings, narration_id: str) -> SpeechPlan:
    narration = _narration(conn, narration_id)
    text = to_speech_text(narration["text"])
    if not text:
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, "the narration has no text to speak", "text")
    voice, language = voice_of(conn, settings.home, narration)
    model_version = load_engine(settings).model_version
    return SpeechPlan(narration_id, text, voice, language, speech_key(text, voice, language, model_version))


def speech_ready(conn: sqlite3.Connection, settings: Settings, key: str) -> bool:
    row = conn.execute("SELECT 1 FROM speech_file WHERE key = ?", (key,)).fetchone()
    return row is not None and speech_path(subject_dir(settings.home, subject_id_of(conn)), key).is_file()


def _make_file(conn: sqlite3.Connection, settings: Settings, plan: SpeechPlan) -> float:
    engine = load_engine(settings)
    folder = subject_dir(settings.home, subject_id_of(conn))
    dest = speech_path(folder, plan.key)
    seconds = encode_m4a(engine.synthesize(plan.text, plan.voice, plan.language), dest)
    conn.execute(
        "INSERT OR REPLACE INTO speech_file (key, path, voice, language, model, seconds, made_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            plan.key,
            dest.relative_to(folder).as_posix(),
            plan.voice,
            plan.language,
            engine.model_version,
            seconds,
            clock.now().isoformat(),
        ),
    )
    return seconds


def speech_job(settings: Settings, conn: sqlite3.Connection, args: Any, progress: ProgressReporter) -> JsonValue:
    wanted = SpeechArgs.model_validate(args)
    plan = plan_speech(conn, settings, wanted.narration_id)
    if speech_ready(conn, settings, plan.key):
        seconds = conn.execute("SELECT seconds FROM speech_file WHERE key = ?", (plan.key,)).fetchone()["seconds"]
    else:
        seconds = _make_file(conn, settings, plan)
    conn.execute("UPDATE narration SET speech_key = ? WHERE id = ?", (plan.key, plan.narration_id))
    return SpeechResult(speech_key=plan.key, seconds=seconds).model_dump()
