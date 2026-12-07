import json
from pathlib import Path

import pytest

from organon.kit.manifest import PluginKind
from organon.kit.new import new_plugin


@pytest.fixture
def make_plugin(tmp_path: Path):
    def make(kind: PluginKind, plugin_id: str, **manifest_changes: str) -> Path:
        folder = new_plugin(kind, plugin_id, tmp_path / "sources")
        manifest_path = folder / "plugin.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) | manifest_changes
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        return folder

    return make
