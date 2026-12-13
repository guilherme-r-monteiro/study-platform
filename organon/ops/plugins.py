import shutil
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field

from organon import clock
from organon.api.registry import OpContext, operation
from organon.errors import Conflict, ErrorCode, NotFound, PluginCheckFailed
from organon.kit.manifest import ManifestUnreadable, PluginKind, load_manifest
from organon.kit.report import CheckStatus
from organon.plugins.catalog import ItemTypeInfo, RendererInfo, item_types_for_path, renderers_for_path
from organon.plugins.core import (
    EnabledPlugin,
    disable_for_path,
    enable_for_path,
    enabled_plugins,
    require_path,
)
from organon.plugins.host import require_audio_grader_enabled
from organon.plugins.index_file import INDEX_LOCK, IndexEntry, InstallReport, PluginIndex, PluginState
from organon.plugins.install import full_report, install
from organon.store.paths import path_database
from organon.store.registry_file import RegistryFile, SubjectKind


class Decision(StrEnum):
    CONFIRM = "confirm"
    REJECT = "reject"


class InstallPluginInput(BaseModel):
    source_path: str = Field(min_length=1)


class InstallPluginOutput(BaseModel):
    plugin_id: str
    version: str
    kind: PluginKind
    state: PluginState
    server_parts: list[str]
    report: InstallReport


class ConfirmPluginInput(BaseModel):
    plugin_id: str
    version: str
    decision: Decision


class ConfirmPluginOutput(BaseModel):
    state: PluginState


class ListPluginsInput(BaseModel):
    subject_id: str | None = None


class PluginSummary(BaseModel):
    plugin_id: str
    version: str
    kind: PluginKind
    state: PluginState
    server_parts: list[str]
    license: str
    paths: list[str]
    title: str
    passed_checks: int


class ListPluginsOutput(BaseModel):
    plugins: list[PluginSummary]


class PathPluginInput(BaseModel):
    subject_id: str
    path_id: str
    plugin_id: str
    major: int = Field(ge=0)


class EnabledOutput(BaseModel):
    enabled: list[EnabledPlugin]


class GetItemTypesInput(BaseModel):
    subject_id: str
    path_id: str


class GetItemTypesOutput(BaseModel):
    item_types: list[ItemTypeInfo]


class GetRenderersInput(BaseModel):
    subject_id: str
    path_id: str


class GetRenderersOutput(BaseModel):
    renderers: list[RendererInfo]


def _unknown_plugin(name: str) -> NotFound:
    return NotFound(ErrorCode.UNKNOWN_PLUGIN, f"no installed plugin {name}", "plugin_id")


@operation("install_plugin", who={"agent"}, writes=True)
def install_plugin(body: InstallPluginInput, context: OpContext) -> InstallPluginOutput:
    entry = install(Path(body.source_path), context.settings.home)
    return InstallPluginOutput(
        plugin_id=entry.plugin_id,
        version=entry.version,
        kind=entry.kind,
        state=entry.state,
        server_parts=entry.server_parts,
        report=entry.report or InstallReport(checks=[]),
    )


def _reject(index: PluginIndex, entry: IndexEntry) -> None:
    index.put(entry.model_copy(update={"state": PluginState.REJECTED}))
    folder = index.folder(entry)
    shutil.rmtree(folder, ignore_errors=True)
    if not any(folder.parent.iterdir()):
        folder.parent.rmdir()


def _confirm(index: PluginIndex, entry: IndexEntry) -> None:
    try:
        report = full_report(index.folder(entry))
    except PluginCheckFailed:
        _reject(index, entry)
        raise
    confirmed = {
        "state": PluginState.CONFIRMED,
        "confirmed_at": clock.now(),
        "report": InstallReport(checks=report.checks),
    }
    index.put(entry.model_copy(update=confirmed))


@operation("confirm_plugin", who={"web"}, writes=True, web_confirmation=True)
def confirm_plugin(body: ConfirmPluginInput, context: OpContext) -> ConfirmPluginOutput:
    index = PluginIndex(context.settings.home)
    with INDEX_LOCK:
        entry = index.find(body.plugin_id, body.version)
        if entry is None:
            raise _unknown_plugin(f"{body.plugin_id} {body.version}")
        if entry.state != PluginState.AWAITING_CONFIRMATION:
            message = f"{entry.plugin_id} {entry.version} is {entry.state}"
            raise Conflict(ErrorCode.VERSION_CONFLICT, message, "version")
        if body.decision == Decision.REJECT:
            _reject(index, entry)
            return ConfirmPluginOutput(state=PluginState.REJECTED)
        _confirm(index, entry)
    return ConfirmPluginOutput(state=PluginState.CONFIRMED)


def _paths_by_plugin(home: Path, subject_id: str | None) -> dict[tuple[str, int], list[str]]:
    if subject_id is None:
        return {}
    entry = RegistryFile(home).find(subject_id)
    if entry is not None and entry.kind == SubjectKind.LEGACY:
        return {}
    paths: dict[tuple[str, int], list[str]] = {}
    with path_database(home, subject_id) as conn:
        for row in conn.execute("SELECT id FROM path ORDER BY id").fetchall():
            for enabled in enabled_plugins(conn, row["id"]):
                paths.setdefault((enabled.plugin_id, enabled.major), []).append(row["id"])
    return paths


def _title(index: PluginIndex, entry: IndexEntry) -> str:
    try:
        return load_manifest(index.folder(entry)).text("title") or entry.plugin_id
    except ManifestUnreadable:
        return entry.plugin_id


def _summary(index: PluginIndex, entry: IndexEntry, paths: dict[tuple[str, int], list[str]]) -> PluginSummary:
    checks = entry.report.checks if entry.report else []
    return PluginSummary(
        plugin_id=entry.plugin_id,
        version=entry.version,
        kind=entry.kind,
        state=entry.state,
        server_parts=entry.server_parts,
        license=entry.license,
        paths=paths.get((entry.plugin_id, entry.major), []),
        title=_title(index, entry),
        passed_checks=sum(check.status == CheckStatus.PASSED for check in checks),
    )


@operation("list_plugins", who={"agent", "web"}, writes=False)
def list_plugins(body: ListPluginsInput, context: OpContext) -> ListPluginsOutput:
    index = PluginIndex(context.settings.home)
    paths = _paths_by_plugin(context.settings.home, body.subject_id)
    newest_first = sorted(reversed(index.entries()), key=lambda entry: entry.installed_at, reverse=True)
    return ListPluginsOutput(plugins=[_summary(index, entry, paths) for entry in newest_first])


@operation("enable_plugin", who={"agent"}, writes=True)
def enable_plugin(body: PathPluginInput, context: OpContext) -> EnabledOutput:
    with path_database(context.settings.home, body.subject_id) as conn:
        require_path(conn, body.path_id)
        index = PluginIndex(context.settings.home)
        versions = index.versions(body.plugin_id, body.major)
        if not versions:
            raise _unknown_plugin(f"{body.plugin_id}@{body.major}")
        if versions[-1].state != PluginState.CONFIRMED:
            message = f"{body.plugin_id} {versions[-1].version} waits for a confirmation in the web interface"
            raise Conflict(ErrorCode.PLUGIN_NOT_CONFIRMED, message, "plugin_id")
        require_audio_grader_enabled(conn, body.path_id, index.folder(versions[-1]))
        enable_for_path(conn, body.path_id, body.plugin_id, body.major)
        return EnabledOutput(enabled=enabled_plugins(conn, body.path_id))


@operation("disable_plugin", who={"agent"}, writes=True)
def disable_plugin(body: PathPluginInput, context: OpContext) -> EnabledOutput:
    with path_database(context.settings.home, body.subject_id) as conn:
        require_path(conn, body.path_id)
        was_enabled = EnabledPlugin(plugin_id=body.plugin_id, major=body.major) in enabled_plugins(conn, body.path_id)
        if not (was_enabled or PluginIndex(context.settings.home).versions(body.plugin_id, body.major)):
            raise _unknown_plugin(f"{body.plugin_id}@{body.major}")
        disable_for_path(conn, body.path_id, body.plugin_id, body.major)
        return EnabledOutput(enabled=enabled_plugins(conn, body.path_id))


@operation("get_item_types", who={"agent", "web"}, writes=False)
def get_item_types(body: GetItemTypesInput, context: OpContext) -> GetItemTypesOutput:
    with path_database(context.settings.home, body.subject_id) as conn:
        return GetItemTypesOutput(item_types=item_types_for_path(conn, body.path_id, context.settings.home))


@operation("get_renderers", who={"web"}, writes=False)
def get_renderers(body: GetRenderersInput, context: OpContext) -> GetRenderersOutput:
    with path_database(context.settings.home, body.subject_id) as conn:
        return GetRenderersOutput(renderers=renderers_for_path(conn, body.path_id, context.settings.home))
