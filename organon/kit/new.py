import json
import shutil
from pathlib import Path

from organon.kit import MANIFEST_FILE_NAME, REPORT_FILE_NAME, TEMPLATES_DIR
from organon.kit.manifest import PluginKind


class TargetExists(Exception):
    pass


def new_plugin(kind: PluginKind, plugin_id: str, dest: Path) -> Path:
    target = dest / plugin_id
    if target.exists():
        raise TargetExists(f"{target} exists")
    shutil.copytree(TEMPLATES_DIR / kind.value, target, ignore=shutil.ignore_patterns("__pycache__", REPORT_FILE_NAME))
    manifest_path = target / MANIFEST_FILE_NAME
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_path.write_text(json.dumps({**manifest, "id": plugin_id}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target
