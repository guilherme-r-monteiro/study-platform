from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Form, UploadFile
from pydantic import BaseModel

from organon.api.registry import OpContext
from organon.engine import unit_recall
from organon.errors import ErrorCode, Invalid
from organon.ops.input_files import UploadedFile, store_input_file
from organon.ops.recall import subject_connection
from organon.store.db import subject_dir

UPLOAD_ROUTE = "/api/v1/upload_recall_audio"
INPUT_FILE_ROUTE = "/api/v1/upload_input_file"
MAX_UPLOAD_BYTES = 50 * 1024 * 1024
CHUNK_BYTES = 1024 * 1024
RECALL_FOLDER = Path("files") / "inputs" / "recall"
EXTENSIONS = {
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/mp4": "m4a",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
}


class UploadOut(BaseModel):
    file_id: str
    job_id: str


def _media_type(upload: UploadFile) -> str:
    base = (upload.content_type or "").split(";")[0].strip().lower()
    if base not in EXTENSIONS:
        raise Invalid(ErrorCode.UNSUPPORTED_MEDIA_TYPE, f"media type {base or 'none'} is not accepted", "file")
    return base


def _write_limited(upload: UploadFile, target: Path) -> None:
    written = 0
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("wb") as stream:
            while chunk := upload.file.read(CHUNK_BYTES):
                written += len(chunk)
                if written > MAX_UPLOAD_BYTES:
                    raise Invalid(ErrorCode.FILE_TOO_LARGE, "the recording is larger than 50 MB", "file")
                stream.write(chunk)
    except Invalid:
        target.unlink(missing_ok=True)
        raise


def _store_upload(context: OpContext, subject_id: str, recall_id: str, upload: UploadFile) -> UploadOut:
    extension = EXTENSIONS[_media_type(upload)]
    relative = RECALL_FOLDER / f"{recall_id}.{extension}"
    with subject_connection(context, subject_id) as conn:
        unit_recall.require_recall(conn, recall_id)
        _write_limited(upload, subject_dir(context.settings.home, subject_id) / relative)
        job_id = unit_recall.attach_audio(conn, recall_id, relative.as_posix(), subject_id)
    context.runner.wake_queued()
    return UploadOut(file_id=recall_id, job_id=job_id)


def install_upload_routes(app: FastAPI, context: OpContext) -> None:
    def upload_recall_audio(
        subject_id: Annotated[str, Form()], recall_id: Annotated[str, Form()], file: UploadFile
    ) -> UploadOut:
        return _store_upload(context, subject_id, recall_id, file)

    app.add_api_route(UPLOAD_ROUTE, upload_recall_audio, methods=["POST"], response_model=UploadOut)

    def upload_input_file(
        subject_id: Annotated[str, Form()], item_id: Annotated[str, Form()], file: UploadFile
    ) -> UploadedFile:
        return store_input_file(context, subject_id, item_id, file)

    app.add_api_route(INPUT_FILE_ROUTE, upload_input_file, methods=["POST"], response_model=UploadedFile)
