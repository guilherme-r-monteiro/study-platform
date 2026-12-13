import json
import sqlite3
from dataclasses import replace
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import AwareDatetime, BaseModel, Field

from organon import clock
from organon.api.registry import OpContext, test_operation
from organon.errors import Conflict, ErrorCode, NotFound
from organon.kit import MANIFEST_FILE_NAME
from organon.kit.harness_server import HARNESS_SCRIPT, HarnessMode, harness_page, render_harness
from organon.kit.manifest import Manifest, ManifestUnreadable, load_manifest
from organon.engine.prebuild import PrebuildResult, prebuild_days
from organon.speech.ahead import make_speech_ready
from organon.plugins.core import enable_core_types, require_path
from organon.plugins.files import TEST_PLUGIN_ID, TestPluginFolders, plugin_base_path
from organon.store.paths import path_database

HARNESS_ROUTE = "/_test/harness"
HARNESS_SCRIPT_ROUTE = "/_test/harness.js"
RENDER_ROUTE = "/_test/render.html"
RENDER_PAGE = Path(__file__).resolve().parents[1] / "web" / "static" / "test" / "render.html"
SCRIPT_TYPE = "text/javascript"
SERVER_HARNESS_PAGE = Path(__file__).resolve().parents[1] / "web" / "static" / "test" / "harness.html"
FIXTURE_DATA_PREFIX = "data:application/json;charset=utf-8,"


class ClockInput(BaseModel):
    now: AwareDatetime


class ClockOutput(BaseModel):
    now: AwareDatetime


class EmptyInput(BaseModel):
    pass


class RunJobsOutput(BaseModel):
    ran: int


class CreatePathRowInput(BaseModel):
    subject_id: str
    path_id: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1, max_length=200)


class CreatePathRowOutput(BaseModel):
    path_id: str


class PrebuildInput(BaseModel):
    subject_id: str
    path_id: str


@test_operation("prebuild")
def prebuild(body: PrebuildInput, context: OpContext) -> PrebuildResult:
    with path_database(context.settings.home, body.subject_id) as conn:
        conn.execute("BEGIN IMMEDIATE")
        require_path(conn, body.path_id)
        day = clock.now().date()
        prepared_ids = prebuild_days(conn, body.path_id, [day], context.settings.home)
        conn.commit()
        make_speech_ready(conn, context.runner, prepared_ids)
        return PrebuildResult(prepared_ids=prepared_ids)


@test_operation("clock")
def set_clock(body: ClockInput) -> ClockOutput:
    clock.set_fixed(body.now)
    return ClockOutput(now=clock.now())


@test_operation("clock_reset")
def reset_clock(body: EmptyInput) -> ClockOutput:
    clock.reset()
    return ClockOutput(now=clock.now())


@test_operation("run_jobs")
def run_jobs(body: EmptyInput, context: OpContext) -> RunJobsOutput:
    return RunJobsOutput(ran=context.runner.run_all_queued())


@test_operation("create_path_row")
def create_path_row(body: CreatePathRowInput, context: OpContext) -> CreatePathRowOutput:
    with path_database(context.settings.home, body.subject_id) as conn:
        try:
            conn.execute("INSERT INTO path (id, title) VALUES (?, ?)", (body.path_id, body.title))
        except sqlite3.IntegrityError as error:
            raise Conflict(ErrorCode.DUPLICATE, f"path {body.path_id} exists", "path_id") from error
        enable_core_types(conn, body.path_id)
    return CreatePathRowOutput(path_id=body.path_id)


def _harness_folder(folder_text: str) -> Manifest:
    folder = Path(folder_text)
    if not folder.is_absolute() or not (folder / MANIFEST_FILE_NAME).is_file():
        raise NotFound(ErrorCode.UNKNOWN_PLUGIN_FOLDER, f"no plugin folder {folder_text}", "dir")
    try:
        return load_manifest(folder)
    except ManifestUnreadable as error:
        raise NotFound(ErrorCode.UNKNOWN_PLUGIN_FOLDER, str(error), "dir") from error


def _inline_fixture(path: Path) -> str:
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise NotFound(ErrorCode.FILE_NOT_FOUND, f"no JSON file {path}", "fixture") from error
    return FIXTURE_DATA_PREFIX + quote(json.dumps(content))


def install_test_harness(app: FastAPI, test_folders: TestPluginFolders) -> None:
    def harness(
        folder_text: Annotated[str, Query(alias="dir")],
        fixture: str = "",
        mode: HarnessMode = HarnessMode.FRAME,
    ) -> HTMLResponse:
        manifest = _harness_folder(folder_text)
        base_path = plugin_base_path(TEST_PLUGIN_ID, test_folders.add(manifest.folder))
        if Path(fixture).is_absolute():
            page = replace(harness_page(manifest, base_path, "", mode), fixture=_inline_fixture(Path(fixture)))
        else:
            page = harness_page(manifest, base_path, fixture, mode)
        return HTMLResponse(render_harness(SERVER_HARNESS_PAGE, page))

    def harness_script() -> FileResponse:
        return FileResponse(HARNESS_SCRIPT, media_type=SCRIPT_TYPE)

    def render_page() -> FileResponse:
        return FileResponse(RENDER_PAGE)

    app.add_api_route(RENDER_ROUTE, render_page, methods=["GET"], response_class=FileResponse, include_in_schema=False)
    app.add_api_route(HARNESS_ROUTE, harness, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
    app.add_api_route(HARNESS_SCRIPT_ROUTE, harness_script, methods=["GET"], response_class=FileResponse, include_in_schema=False)
