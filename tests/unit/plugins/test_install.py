import zipfile
from pathlib import Path

import pytest

from organon.errors import OrganonError
from organon.kit.manifest import PluginKind
from organon.kit.pack import pack_plugin
from organon.plugins.index_file import PluginIndex, PluginState
from organon.plugins.install import install


def test_failed_check_removes_copy_and_lists_checks(home: Path, make_plugin) -> None:
    source = make_plugin(PluginKind.ITEM_TYPE, "bad-one", license="NOT-A-LICENSE")
    with pytest.raises(OrganonError) as caught:
        install(source, home)
    assert caught.value.code == "plugin_check_failed"
    assert [entry.field for entry in caught.value.entries()] == ["package.license_spdx"]
    assert not (home / "plugins" / "bad-one").exists()
    assert PluginIndex(home).entries() == []


def test_zip_with_parent_path_is_refused(home: Path, tmp_path: Path) -> None:
    archive = tmp_path / "evil.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("plugin.json", "{}")
        bundle.writestr("../x", "out")
    with pytest.raises(OrganonError) as caught:
        install(archive, home)
    assert caught.value.code == "schema_violation"
    assert not list(home.rglob("x"))
    assert not list(home.rglob("plugin.json"))


def test_folder_with_link_is_refused(home: Path, tmp_path: Path, make_plugin) -> None:
    source = make_plugin(PluginKind.ITEM_TYPE, "linked")
    (source / "secret").symlink_to(tmp_path)
    with pytest.raises(OrganonError) as caught:
        install(source, home)
    assert caught.value.code == "schema_violation"


def test_same_version_other_content_conflicts(home: Path, make_plugin) -> None:
    source = make_plugin(PluginKind.ITEM_TYPE, "twice")
    first = install(source, home)
    assert install(source, home) == first
    (source / "frame" / "style.css").write_text("body{}", encoding="utf-8")
    with pytest.raises(OrganonError) as caught:
        install(source, home)
    assert (caught.value.code, caught.value.status) == ("version_conflict", 409)


def test_packed_zip_installs_as_the_same_content(home: Path, tmp_path: Path, make_plugin) -> None:
    source = make_plugin(PluginKind.ITEM_TYPE, "zipped")
    archive = pack_plugin(source, tmp_path / "out").archive
    first = install(archive, home)
    assert first.state == PluginState.CONFIRMED
    assert install(source, home) == first
    assert (home / "plugins" / "zipped" / "1.0.0" / "plugin.json").is_file()


def test_worker_plugin_awaits_confirmation(home: Path, make_plugin) -> None:
    entry = install(make_plugin(PluginKind.INGESTOR, "reader"), home)
    assert entry.state == PluginState.AWAITING_CONFIRMATION
    assert entry.server_parts == ["worker/main.py", "worker/organon_worker.py"]
