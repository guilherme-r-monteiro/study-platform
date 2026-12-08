import sqlite3
from pathlib import Path

from pydantic import BaseModel, JsonValue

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


class ItemTypeInfo(BaseModel):
    type: str
    plugin_id: str
    version: str
    schemas: ItemTypeSchemas
    needs: Needs
    grade: dict[str, JsonValue]
    thresholds: Thresholds
    self_rated: bool
    view_url: str


def _view_url(entry: IndexEntry, manifest: Manifest) -> str:
    return f"/plugins/{entry.plugin_id}/{entry.version}/{manifest.text('frame')}"


def _info(index: PluginIndex, entry: IndexEntry) -> ItemTypeInfo:
    folder = index.folder(entry)
    manifest = load_manifest(folder)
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
            "view_url": _view_url(entry, manifest),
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
    return [_info(index, entry) for entry in _enabled_entries(conn, path_id, index, PluginKind.ITEM_TYPE)]
