import mimetypes
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from organon.errors import ErrorCode, NotFound
from organon.settings import Settings
from organon.store.db import subject_dir
from organon.store.registry_file import RegistryFile

MEDIA_ROUTE = "/media/{subject_id}/{relative_path:path}"
FILES_FOLDER = "files"

mimetypes.add_type("audio/mp4", ".m4a")


def _files_root(settings: Settings, subject_id: str) -> Path:
    if subject_id not in {entry.subject_id for entry in RegistryFile(settings.home).subjects()}:
        raise NotFound(ErrorCode.UNKNOWN_SUBJECT, f"no subject {subject_id}", "subject_id")
    return (subject_dir(settings.home, subject_id) / FILES_FOLDER).resolve()


def _resolve_file(root: Path, relative_path: str) -> Path:
    try:
        target = (root / relative_path).resolve()
    except ValueError as error:
        raise NotFound(ErrorCode.UNKNOWN_MEDIA, "no such file", "path") from error
    if not (target.is_relative_to(root) and target.is_file()):
        raise NotFound(ErrorCode.UNKNOWN_MEDIA, "no such file", "path")
    return target


def _media_endpoint(settings: Settings) -> Callable[[str, str], FileResponse]:
    def media(subject_id: str, relative_path: str) -> FileResponse:
        return FileResponse(_resolve_file(_files_root(settings, subject_id), relative_path))

    return media


def install_media_route(app: FastAPI, settings: Settings) -> None:
    app.add_api_route(
        MEDIA_ROUTE, _media_endpoint(settings), methods=["GET"], response_class=FileResponse, include_in_schema=False
    )
