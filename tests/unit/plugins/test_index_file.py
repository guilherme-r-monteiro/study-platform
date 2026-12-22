from pathlib import Path

from organon import clock
from organon.kit.manifest import PluginKind
from organon.plugins.builtin import register_builtins
from organon.plugins.index_file import IndexEntry, PluginIndex, PluginOrigin, PluginState
from organon.kit.new import new_plugin


def _entry(version: str, state: PluginState = PluginState.CONFIRMED) -> IndexEntry:
    return IndexEntry(
        plugin_id="p",
        version=version,
        kind=PluginKind.ITEM_TYPE,
        contract="item-type@1",
        origin=PluginOrigin.INSTALLED,
        state=state,
        server_parts=[],
        license="Apache-2.0",
        content_sha256=version,
        installed_at=clock.now(),
    )


def test_versions_are_in_semantic_order_without_rejected(home: Path) -> None:
    index = PluginIndex(home)
    for version in ("1.10.0", "1.2.0", "1.10.0-rc.1", "2.0.0"):
        index.put(_entry(version))
    index.put(_entry("1.11.0", PluginState.REJECTED))
    assert [entry.version for entry in PluginIndex(home).versions("p", 1)] == ["1.2.0", "1.10.0-rc.1", "1.10.0"]


def test_builtins_register_as_confirmed_once(home: Path, tmp_path: Path) -> None:
    repo_root = tmp_path / "repo"
    new_plugin(PluginKind.INGESTOR, "text", repo_root / "plugins" / "builtin")
    index = PluginIndex(home)
    register_builtins(index, repo_root)
    first = index.entries()
    register_builtins(index, repo_root)
    assert index.entries() == first
    assert [(e.plugin_id, e.origin, e.state, e.report) for e in first] == [
        ("text", PluginOrigin.BUILTIN, PluginState.CONFIRMED, None)
    ]


def test_builtins_keep_the_index_file_when_only_the_order_differs(home: Path, tmp_path: Path) -> None:
    repo_root = tmp_path / "repo"
    new_plugin(PluginKind.INGESTOR, "text", repo_root / "plugins" / "builtin")
    index = PluginIndex(home)
    register_builtins(index, repo_root)
    index.put(_entry("1.0.0"))
    before = index.entries()
    register_builtins(index, repo_root)
    assert index.entries() == before
