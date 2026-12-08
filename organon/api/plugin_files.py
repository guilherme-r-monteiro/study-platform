from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse

from organon.errors import ErrorCode, NotFound
from organon.plugins.files import (
    TEST_PLUGIN_ID,
    TestPluginFolders,
    guarded_script,
    is_code_runner,
    is_script,
    plugin_base_path,
    plugin_file,
    plugin_file_headers,
    plugin_media_type,
    resolve_plugin_dir,
)
from organon.settings import Settings

PLUGIN_FILE_ROUTE = "/plugins/{plugin_id}/{version}/{file_path:path}"


def _plugin_folder(settings: Settings, test_folders: TestPluginFolders, plugin_id: str, version: str) -> Path | None:
    if plugin_id == TEST_PLUGIN_ID:
        return test_folders.get(version) if settings.test_mode else None
    return resolve_plugin_dir(plugin_id, version, settings.home)


def _plugin_file_endpoint(settings: Settings, test_folders: TestPluginFolders) -> Callable[[Request, str, str, str], Response]:
    def plugin_file_route(request: Request, plugin_id: str, version: str, file_path: str) -> Response:
        folder = _plugin_folder(settings, test_folders, plugin_id, version)
        target = plugin_file(folder, file_path) if folder is not None else None
        if folder is None or target is None:
            raise NotFound(ErrorCode.UNKNOWN_PLUGIN_FILE, "no such plugin file", "path")
        base = str(request.base_url).rstrip("/") + plugin_base_path(plugin_id, version)
        headers = plugin_file_headers(base, is_code_runner(folder), versioned=plugin_id != TEST_PLUGIN_ID)
        media_type = plugin_media_type(target)
        if not is_script(media_type):
            return FileResponse(target, headers=headers, media_type=media_type)
        return Response(guarded_script(target), headers=headers, media_type=f"{media_type}; charset=utf-8")

    return plugin_file_route


def install_plugin_file_route(app: FastAPI, settings: Settings, test_folders: TestPluginFolders) -> None:
    app.add_api_route(
        PLUGIN_FILE_ROUTE,
        _plugin_file_endpoint(settings, test_folders),
        methods=["GET"],
        response_class=FileResponse,
        include_in_schema=False,
    )
