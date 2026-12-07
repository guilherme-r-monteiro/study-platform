import os
import tempfile
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel

REGISTRY_NAME = "registry.json"


class SubjectKind(StrEnum):
    SUBJECT = "subject"
    LEGACY = "legacy"


class SubjectEntry(BaseModel):
    subject_id: str
    title: str
    language: str
    kind: SubjectKind = SubjectKind.SUBJECT
    db_path: str | None = None


class ActivePath(BaseModel):
    subject_id: str
    path_id: str


class RegistryDocument(BaseModel):
    subjects: list[SubjectEntry] = []
    active: ActivePath | None = None


def write_atomically(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.stem}-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


class RegistryFile:
    def __init__(self, home: Path) -> None:
        self.path = home / REGISTRY_NAME

    def subjects(self) -> list[SubjectEntry]:
        return self._read().subjects

    def find(self, subject_id: str) -> SubjectEntry | None:
        return next((entry for entry in self.subjects() if entry.subject_id == subject_id), None)

    def add_subject(self, entry: SubjectEntry) -> None:
        document = self._read()
        self._write(document.model_copy(update={"subjects": [*document.subjects, entry]}))

    def active(self) -> ActivePath | None:
        return self._read().active

    def set_active(self, subject_id: str, path_id: str) -> None:
        active = ActivePath(subject_id=subject_id, path_id=path_id)
        self._write(self._read().model_copy(update={"active": active}))

    def _read(self) -> RegistryDocument:
        if not self.path.exists():
            return RegistryDocument()
        return RegistryDocument.model_validate_json(self.path.read_text(encoding="utf-8"))

    def _write(self, document: RegistryDocument) -> None:
        write_atomically(self.path, document.model_dump_json(indent=2))
