from pathlib import Path

from organon import clock
from organon.kit import MANIFEST_FILE_NAME
from organon.kit.manifest import load_manifest
from organon.plugins.index_file import (
    BUILTIN_FOLDER,
    INDEX_LOCK,
    IndexEntry,
    PluginIndex,
    PluginOrigin,
    PluginState,
)
from organon.plugins.install import content_sha256, server_parts


def _by_key(entries: list[IndexEntry]) -> dict[tuple[str, str], IndexEntry]:
    return {(e.plugin_id, e.version): e for e in entries}


def _entry(folder: Path, known: dict[tuple[str, str], IndexEntry]) -> IndexEntry:
    manifest = load_manifest(folder)
    key = (manifest.text("id"), manifest.text("version"))
    previous = known.get(key)
    installed_at = previous.installed_at if previous else clock.now()
    return IndexEntry(
        plugin_id=key[0],
        version=key[1],
        kind=manifest.kind,
        contract=manifest.text("contract"),
        origin=PluginOrigin.BUILTIN,
        state=PluginState.CONFIRMED,
        server_parts=server_parts(folder, manifest),
        license=manifest.text("license"),
        content_sha256=content_sha256(folder),
        installed_at=installed_at,
        confirmed_at=installed_at,
    )


def register_builtins(index: PluginIndex, repo_root: Path) -> None:
    folders = sorted(path.parent for path in (repo_root / BUILTIN_FOLDER).glob(f"*/{MANIFEST_FILE_NAME}"))
    with INDEX_LOCK:
        current = index.entries()
        known = _by_key([e for e in current if e.origin == PluginOrigin.BUILTIN])
        builtins = [_entry(folder, known) for folder in folders]
        replaced = {(e.plugin_id, e.version) for e in builtins}
        installed = [
            e for e in current if e.origin == PluginOrigin.INSTALLED and (e.plugin_id, e.version) not in replaced
        ]
        merged = [*installed, *builtins]
        if _by_key(merged) != _by_key(current):
            index.replace_all(merged)
