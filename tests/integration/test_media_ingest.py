import json
from pathlib import Path

import pytest

from organon.plugins.builtin import register_builtins
from organon.plugins.index_file import REPOSITORY_ROOT, PluginIndex
from organon.plugins.workers import close_pool, pool_for
from organon.settings import load_settings
from organon.setup_models import ModelCheckFailed, models_dir, verify_all

FIXTURE = REPOSITORY_ROOT / "tests" / "fixtures" / "corpus" / "es-quijote-90s.m4a"
INSTALLED_HOME = load_settings().home


def models_downloaded() -> bool:
    try:
        verify_all(INSTALLED_HOME)
    except ModelCheckFailed:
        return False
    return True


@pytest.mark.model
def test_fixture_audio_gives_timed_passages(home: Path, tmp_path: Path) -> None:
    if not models_downloaded():
        pytest.skip("run organon setup first")
    register_builtins(PluginIndex(home), REPOSITORY_ROOT)
    out = tmp_path / "out.jsonl"
    params = {
        "raw_path": str(FIXTURE),
        "source": {"title": "Quijote", "language": "es"},
        "params": {"leaf_min_seconds": 30},
        "out_path": str(out),
        "model_dir": str(models_dir(INSTALLED_HOME)),
        "threads": 2,
    }
    try:
        pool_for(home).call("media", "1.0.0", "ingest", params)
    finally:
        close_pool(home)
    lines = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    passages = [line for line in lines if line["kind"] == "passage"]
    assert passages[0]["locator"]["start_s"] <= 2
    assert 85 <= passages[-1]["locator"]["end_s"] <= 90.5
    assert {line["structure_origin"] for line in lines if line["kind"] == "unit"} == {"topic_cut"}
