import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from corpus_api import QUIJOTE, add_markdown, call, new_subject, outline_leaves
from organon.corpus import hooks
from organon.kit.manifest import PluginKind
from organon.kit.new import new_plugin
from organon.plugins.index_file import IndexEntry, PluginIndex, PluginOrigin, PluginState
from organon.settings import Settings

BAD_INGEST = '''

def INGEST(params: dict) -> list[dict]:
    locator = {"line_start": 1, "line_end": 1}
    unit = {"kind": "unit", "ref": "u0", "parent_ref": None, "ordinal": 0, "title": "Stub",
            "structure_origin": "heading", "locator_start": locator, "locator_end": locator}
    return [unit, {"kind": "passage", "unit_ref": "u0", "ordinal": 0, "locator": locator, "ocr": False}]


register("ingest", INGEST)
'''


def install_stub(settings: Settings, tmp_path: Path) -> None:
    source = new_plugin(PluginKind.INGESTOR, "stub", tmp_path / "sources")
    with (source / "worker" / "main.py").open("a", encoding="utf-8") as worker:
        worker.write(BAD_INGEST)
    shutil.copytree(source, settings.home / "plugins" / "stub" / "1.0.0")
    entry = IndexEntry(
        plugin_id="stub",
        version="1.0.0",
        kind=PluginKind.INGESTOR,
        contract="ingestor@1",
        origin=PluginOrigin.INSTALLED,
        state=PluginState.CONFIRMED,
        server_parts=["worker"],
        license="Apache-2.0",
        content_sha256="0" * 64,
        installed_at=datetime.now(UTC),
    )
    PluginIndex(settings.home).put(entry)


def test_bad_output_line_fails_job_with_schema_violation(client: TestClient, test_settings: Settings, tmp_path: Path) -> None:
    install_stub(test_settings, tmp_path)
    subject_id = new_subject(client)
    source_id, job = add_markdown(client, subject_id, ingestor="stub")
    assert job["state"] == "failed"
    assert job["error"]["code"] == "schema_violation"
    assert "line 2" in job["error"]["message"]
    report = call(client, "get_ingest_report", {"subject_id": subject_id, "source_id": source_id})
    assert (report["state"], report["error"]["code"]) == ("failed", "schema_violation")
    assert outline_leaves(client, subject_id, source_id) == []


def test_after_ingest_hook_runs(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hooks, "AFTER_INGEST_HOOKS", [])
    seen: list[tuple[str, int]] = []
    hooks.register_after_ingest(lambda conn, source_id: seen.append(
        (source_id, conn.execute("SELECT count(*) FROM passage").fetchone()[0])
    ))
    subject_id = new_subject(client)
    source_id, job = add_markdown(client, subject_id, path=QUIJOTE)
    assert job["state"] == "done", job
    assert [hook_source for hook_source, _ in seen] == [source_id]
    assert seen[0][1] > 0
