import mimetypes
import sqlite3
from dataclasses import dataclass, replace
from pathlib import Path

from organon.corpus.structure import CorpusParams, IngestWarning
from organon.errors import ErrorCode, Invalid
from organon.kit.manifest import Manifest, ManifestUnreadable, PluginKind, load_manifest
from organon.plugins.index_file import IndexEntry, PluginIndex, PluginState
from organon.plugins.services import DOCLING_SERVICE, docling_ready

FILE_TYPES_FIELD = "file_types"
EXTENSIONS_FIELD = "extensions"
MEDIA_TYPES_FIELD = "media_types"
PDF_EXTENSION = ".pdf"
DEFAULT_PDF_INGESTOR = "pdf"
FALLBACK_PDF_INGESTOR = "pdf"
DEFAULT_UNAVAILABLE_WARNING = "default_ingestor_unavailable"

SourceRow = sqlite3.Row


@dataclass(frozen=True)
class PluginInfo:
    plugin_id: str
    version: str
    kind: PluginKind
    state: PluginState
    extensions: tuple[str, ...]
    media_types: tuple[str, ...]
    available: bool = True

    @property
    def confirmed_ingestor(self) -> bool:
        return self.kind == PluginKind.INGESTOR and self.state == PluginState.CONFIRMED and self.available


def source_extension(source: SourceRow) -> str:
    return Path(
        source["raw_path"] or source["origin_path"] or source["origin_url"] or ""
    ).suffix.lower()


def _media_type(extension: str) -> str | None:
    return mimetypes.guess_type(f"file{extension}", strict=False)[0]


def choose_ingestor(
    source: SourceRow,
    forced: str | None,
    plugins: list[PluginInfo],
    params: CorpusParams,
) -> str:
    if forced:
        return forced
    extension = source_extension(source)
    confirmed = [plugin for plugin in plugins if plugin.confirmed_ingestor]
    default = params.default_ingestors.get(extension.lstrip("."))
    if default is not None and any(plugin.plugin_id == default for plugin in confirmed):
        return default
    if extension == PDF_EXTENSION:
        for preferred in (DEFAULT_PDF_INGESTOR, FALLBACK_PDF_INGESTOR):
            if any(plugin.plugin_id == preferred for plugin in confirmed):
                return preferred
    media_type = _media_type(extension)
    for plugin in confirmed:
        if extension in plugin.extensions or (
            media_type is not None and media_type in plugin.media_types
        ):
            return plugin.plugin_id
    raise Invalid(
        ErrorCode.NO_INGESTOR_FOR_TYPE,
        f"no confirmed ingestor reads {extension or 'this file'}",
        "ingestor",
    )


def default_warnings(
    source: SourceRow,
    forced: str | None,
    chosen: str,
    plugins: list[PluginInfo],
    params: CorpusParams,
) -> list[IngestWarning]:
    default_installed = any(p.confirmed_ingestor and p.plugin_id == DEFAULT_PDF_INGESTOR for p in plugins)
    if (
        forced
        or default_installed
        or source_extension(source) != PDF_EXTENSION
        or params.default_ingestors.get(PDF_EXTENSION.lstrip(".")) == chosen
    ):
        return []
    message = f"the default PDF ingestor {DEFAULT_PDF_INGESTOR} is not installed; {chosen} was used"
    return [IngestWarning(code=DEFAULT_UNAVAILABLE_WARNING, message=message, locator=None)]


def _file_types(manifest: Manifest) -> tuple[tuple[str, ...], tuple[str, ...]]:
    file_types = manifest.kind_fields.get(FILE_TYPES_FIELD)
    if not isinstance(file_types, dict):
        return (), ()
    extensions = file_types.get(EXTENSIONS_FIELD)
    media_types = file_types.get(MEDIA_TYPES_FIELD)
    return (
        tuple(str(e).lower() for e in extensions) if isinstance(extensions, list) else (),
        tuple(str(m).lower() for m in media_types) if isinstance(media_types, list) else (),
    )


def _service_available(manifest: Manifest, home: Path) -> bool:
    needs = manifest.data.get("needs")
    services = needs.get("services") if isinstance(needs, dict) else None
    if not isinstance(services, list) or DOCLING_SERVICE not in services:
        return True
    return docling_ready(home)


def _info(home: Path, index: PluginIndex, entry: IndexEntry) -> PluginInfo:
    unread = PluginInfo(entry.plugin_id, entry.version, entry.kind, entry.state, (), ())
    if entry.kind != PluginKind.INGESTOR:
        return unread
    try:
        manifest = load_manifest(index.folder(entry))
    except ManifestUnreadable:
        return unread
    extensions, media_types = _file_types(manifest)
    return replace(
        unread, extensions=extensions, media_types=media_types, available=_service_available(manifest, home)
    )


def installed_plugins(home: Path) -> list[PluginInfo]:
    index = PluginIndex(home)
    return [_info(home, index, entry) for entry in index.entries()]
