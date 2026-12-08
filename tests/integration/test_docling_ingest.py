import json
import re

import pytest
from fastapi.testclient import TestClient

from corpus_api import call, new_subject, outline_leaves
from organon.plugins.index_file import REPOSITORY_ROOT
from organon.settings import load_settings
from organon.setup_models import docling_installed, download_docling, models_dir

FORMULAS = REPOSITORY_ROOT / "tests" / "fixtures" / "formulas"
INSTALLED_HOME = load_settings().home
INGEST_TIMEOUT_S = 1200.0
POLL_S = 1.0

pytestmark = [pytest.mark.docling, pytest.mark.skipif(not docling_installed(), reason="needs the extra docling")]


@pytest.fixture
def docling_models(home) -> None:
    download_docling(INSTALLED_HOME)
    models_dir(home).parent.mkdir(parents=True, exist_ok=True)
    models_dir(home).symlink_to(models_dir(INSTALLED_HOME), target_is_directory=True)


def test_formulas_pdf_gives_latex_and_figure(docling_models: None, client: TestClient) -> None:
    import time

    oracle = json.loads((FORMULAS / "expected.json").read_text(encoding="utf-8"))
    subject_id = new_subject(client, leaf_min_words=1)
    body = {
        "subject_id": subject_id,
        "file_path": str(FORMULAS / "formulas.pdf"),
        "type": "pdf",
        "language": "es",
        "title": "Formulas",
        "ingestor": "pdf-docling",
    }
    answer = call(client, "add_source", body)
    deadline = time.monotonic() + INGEST_TIMEOUT_S
    job = call(client, "get_job", {"job_id": answer["job_id"]})
    while job["state"] not in ("done", "failed") and time.monotonic() < deadline:
        time.sleep(POLL_S)
        job = call(client, "get_job", {"job_id": answer["job_id"]})
    assert job["state"] == "done", job
    leaves = outline_leaves(client, subject_id, answer["source_id"])
    assert [leaf["title"] for leaf in leaves] == oracle["leaf_titles"]
    units = [
        call(client, "get_unit", {"subject_id": subject_id, "unit_id": leaf["unit_id"], "format": "text"})
        for leaf in leaves
    ]
    text = "\n".join(unit["text"] for unit in units)
    assert all(re.search(pattern, text) for pattern in oracle["formula_patterns"]), text
    for wanted in oracle["figures"]:
        unit = next(unit for unit in units if unit["title"] == wanted["leaf_title"])
        figure = next(f for f in unit["figures"] if wanted["caption_contains"] in f["caption"])
        assert (figure["page"], len(figure["region"])) == (wanted["page"], 4)
        assert client.get(figure["url"]).content.startswith(b"\x89PNG")
