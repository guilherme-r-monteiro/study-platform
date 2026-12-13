import sqlite3
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field, JsonValue

from organon.kit.files import read_json
from organon.kit.manifest import Manifest, PluginKind, load_manifest
from organon.plugins.core import EnabledPlugin, enabled_plugins, require_path
from organon.plugins.index_file import IndexEntry, PluginIndex, PluginState
from organon.plugins.needs import Needs
from organon.settings import load_settings


class ItemTypeSchemas(BaseModel):
    body: JsonValue
    answer: JsonValue
    input: JsonValue


class Thresholds(BaseModel):
    fail_below: float
    pass_at: float


class RendererInfo(BaseModel):
    plugin_id: str
    version: str
    languages: list[str]
    view_url: str


class ItemView(StrEnum):
    FRAME = "frame"
    TOOL = "tool"


class ToolInfo(BaseModel):
    tool: str
    needs: Needs
    checks: dict[str, JsonValue]


class ItemTypeInfo(BaseModel):
    type: str
    plugin_id: str
    version: str
    schemas: ItemTypeSchemas
    needs: Needs
    grade: dict[str, JsonValue]
    thresholds: Thresholds
    self_rated: bool
    accepts_files: bool = False
    host_submit: bool = False
    audio_grader: str | None = None
    context: str | None = Field(default=None, exclude=True)
    view: ItemView
    view_url: str | None
    tools: list[ToolInfo]


def _view_url(entry: IndexEntry, manifest: Manifest) -> str:
    return f"/plugins/{entry.plugin_id}/{entry.version}/{manifest.text('frame')}"


def _item_view(manifest: Manifest) -> ItemView:
    return ItemView.TOOL if manifest.kind_fields.get("view") == ItemView.TOOL else ItemView.FRAME


def _tool_info(entry: IndexEntry, manifest: Manifest) -> ToolInfo:
    checks = manifest.kind_fields.get("checks")
    return ToolInfo.model_validate(
        {
            "tool": f"{entry.plugin_id}@{entry.major}",
            "needs": manifest.data["needs"],
            "checks": checks if isinstance(checks, dict) else {},
        }
    )


def _info(index: PluginIndex, entry: IndexEntry, tools: list[ToolInfo]) -> ItemTypeInfo:
    folder = index.folder(entry)
    manifest = load_manifest(folder)
    view = _item_view(manifest)
    return ItemTypeInfo.model_validate(
        {
            "type": f"{entry.plugin_id}@{entry.major}",
            "plugin_id": entry.plugin_id,
            "version": entry.version,
            "schemas": {name: read_json(folder / path) for name, path in manifest.schemas.items()},
            "needs": manifest.data["needs"],
            "grade": manifest.kind_fields["grade"],
            "thresholds": manifest.kind_fields["thresholds"],
            "self_rated": manifest.kind_fields["self_rated"],
            "accepts_files": manifest.kind_fields.get("accepts_files", False),
            "host_submit": manifest.kind_fields.get("host_submit", False),
            "audio_grader": manifest.kind_fields.get("audio_grader"),
            "context": manifest.kind_fields.get("context"),
            "view": view,
            "view_url": _view_url(entry, manifest) if view == ItemView.FRAME else None,
            "tools": tools if view == ItemView.TOOL else [],
        }
    )


def _newest_confirmed(index: PluginIndex, enabled: EnabledPlugin) -> IndexEntry | None:
    versions = index.versions(enabled.plugin_id, enabled.major)
    confirmed = [entry for entry in versions if entry.state == PluginState.CONFIRMED]
    return confirmed[-1] if confirmed else None


def _enabled_entries(
    conn: sqlite3.Connection, path_id: str, index: PluginIndex, kind: PluginKind
) -> list[IndexEntry]:
    require_path(conn, path_id)
    entries = (_newest_confirmed(index, enabled) for enabled in enabled_plugins(conn, path_id))
    return [entry for entry in entries if entry is not None and entry.kind == kind]


def renderers_for_path(conn: sqlite3.Connection, path_id: str, home: Path) -> list[RendererInfo]:
    index = PluginIndex(home)
    loaded = [
        (entry, load_manifest(index.folder(entry)))
        for entry in _enabled_entries(conn, path_id, index, PluginKind.RENDERER)
    ]
    winners = {
        language: entry.plugin_id for entry, manifest in loaded for language in manifest.kind_fields["languages"]
    }
    renderers = (
        RendererInfo(
            plugin_id=entry.plugin_id,
            version=entry.version,
            languages=[name for name in manifest.kind_fields["languages"] if winners[name] == entry.plugin_id],
            view_url=_view_url(entry, manifest),
        )
        for entry, manifest in loaded
    )
    return [renderer for renderer in renderers if renderer.languages]


def item_types_for_path(conn: sqlite3.Connection, path_id: str, home: Path | None = None) -> list[ItemTypeInfo]:
    index = PluginIndex(home or load_settings().home)
    tools = [
        _tool_info(entry, load_manifest(index.folder(entry)))
        for entry in _enabled_entries(conn, path_id, index, PluginKind.TOOL)
    ]
    return [_info(index, entry, tools) for entry in _enabled_entries(conn, path_id, index, PluginKind.ITEM_TYPE)]
