import sqlite3
from dataclasses import dataclass
from pathlib import Path

from pydantic import JsonValue

from organon.errors import ErrorCode, Invalid, NotFound
from organon.kit.manifest import Manifest, ManifestUnreadable, load_manifest
from organon.plugins.core import EnabledPlugin, enable_core_types, enabled_plugins
from organon.plugins.index_file import PluginIndex, PluginState
from organon.plugins.services import available_services
from organon.plugins.worker_process import Reply
from organon.plugins.workers import pool_for
from organon.settings import Settings, load_settings

__all__ = [
    "AUDIO_GRADER_FIELD",
    "ConfirmedPlugin",
    "PluginHost",
    "call_worker",
    "enable_core_types",
    "require_audio_grader_enabled",
    "service_available",
]

AUDIO_GRADER_FIELD = "audio_grader"
GRADER_REFERENCE_SEPARATOR = "@"


@dataclass(frozen=True)
class ConfirmedPlugin:
    plugin_id: str
    version: str
    manifest: Manifest


class PluginHost:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def call_worker(
        self, plugin_id: str, version: str, method: str, params: dict[str, JsonValue], timeout_s: float | None = None
    ) -> Reply:
        return pool_for(self._settings.home).call(plugin_id, version, method, params, timeout_s)

    def newest_confirmed(self, plugin_id: str, major: int) -> ConfirmedPlugin:
        index = PluginIndex(self._settings.home)
        confirmed = [entry for entry in index.versions(plugin_id, major) if entry.state == PluginState.CONFIRMED]
        if not confirmed:
            raise NotFound(ErrorCode.UNKNOWN_PLUGIN, f"no confirmed plugin {plugin_id}@{major}")
        return ConfirmedPlugin(plugin_id, confirmed[-1].version, load_manifest(index.folder(confirmed[-1])))


def call_worker(
    plugin_id: str, version: str, method: str, params: dict[str, JsonValue], timeout_s: float | None = None
) -> Reply:
    return PluginHost(load_settings()).call_worker(plugin_id, version, method, params, timeout_s)


def service_available(name: str) -> bool:
    return name in available_services()


def split_grader_reference(reference: str) -> EnabledPlugin:
    plugin_id, _, major = reference.partition(GRADER_REFERENCE_SEPARATOR)
    if not plugin_id or not major.isdecimal():
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, f"{reference!r} is not <plugin_id>@<major>", AUDIO_GRADER_FIELD)
    return EnabledPlugin(plugin_id=plugin_id, major=int(major))


def require_audio_grader_enabled(conn: sqlite3.Connection, path_id: str, folder: Path) -> None:
    try:
        reference = load_manifest(folder).kind_fields.get(AUDIO_GRADER_FIELD)
    except ManifestUnreadable:
        return
    if not isinstance(reference, str):
        return
    if split_grader_reference(reference) not in enabled_plugins(conn, path_id):
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, f"enable the audio grader {reference} for this path first", AUDIO_GRADER_FIELD)
