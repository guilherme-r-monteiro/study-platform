import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from corpus_api import add_markdown, call, new_subject, outline_leaves
from organon.kit.manifest import PluginKind
from organon.kit.new import new_plugin
from organon.plugins.index_file import IndexEntry, PluginIndex, PluginOrigin, PluginState
from organon.settings import Settings
from organon.store.db import subject_dir

PNG = b"\x89PNG\r\n\x1a\n"
STUB_INGEST = '''

def INGEST(params: dict) -> list[dict]:
    from pathlib import Path

    figures = Path(params["out_path"]).parent / "figures"
    figures.mkdir()
    (figures / "1.png").write_bytes(b"\\x89PNG\\r\\n\\x1a\\n")
    locator = {"line_start": 1, "line_end": 1}
    unit = {"kind": "unit", "ref": "u0", "parent_ref": None, "ordinal": 0, "title": "Stub",
            "structure_origin": "heading", "locator_start": locator, "locator_end": locator}
    passage = {"kind": "passage", "unit_ref": "u0", "ordinal": 0, "text": "words", "locator": locator, "ocr": False}
    figure = {"kind": "figure", "unit_ref": "u0", "file": FIGURE_FILE, "page": 2,
              "region": [1, 2, 3, 4], "caption": "Figure 1"}
    return [unit, passage, figure]


register("ingest", INGEST)
'''


def install_stub(settings: Settings, tmp_path: Path, figure_file: str) -> None:
    source = new_plugin(PluginKind.INGESTOR, "stub", tmp_path / "sources")
    with (source / "worker" / "main.py").open("a", encoding="utf-8") as worker:
        worker.write(STUB_INGEST.replace("FIGURE_FILE", repr(figure_file)))
    shutil.copytree(source, settings.home / "plugins" / "stub" / "1.0.0")
    PluginIndex(settings.home).put(
        IndexEntry(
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
    )


def test_figure_file_is_served_and_listed_in_unit(client: TestClient, test_settings: Settings, tmp_path: Path) -> None:
    install_stub(test_settings, tmp_path, "figures/1.png")
    subject_id = new_subject(client, leaf_min_words=1)
    source_id, job = add_markdown(client, subject_id, ingestor="stub")
    assert job["state"] == "done", job
    unit_id = outline_leaves(client, subject_id, source_id)[0]["unit_id"]
    figure = call(client, "get_unit", {"subject_id": subject_id, "unit_id": unit_id, "format": "text"})["figures"][0]
    assert figure["url"] == f"/media/{subject_id}/figures/{source_id}/1.png"
    assert (figure["page"], figure["region"], figure["caption"]) == (2, [1, 2, 3, 4], "Figure 1")
    assert (subject_dir(test_settings.home, subject_id) / "files" / "figures" / source_id / "1.png").is_file()
    served = client.get(figure["url"])
    assert (served.status_code, served.content) == (200, PNG)


@pytest.mark.parametrize("figure_file", ["../outside.png", "/etc/hostname", "figures/missing.png"])
def test_figure_outside_the_output_folder_fails_the_job(
    client: TestClient, test_settings: Settings, tmp_path: Path, figure_file: str
) -> None:
    install_stub(test_settings, tmp_path, figure_file)
    subject_id = new_subject(client, leaf_min_words=1)
    _, job = add_markdown(client, subject_id, ingestor="stub")
    assert (job["state"], job["error"]["code"]) == ("failed", "schema_violation")
