import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from organon.api.app import create_app
from organon import cli
from organon.cli import app
from organon.corpus.embedding import EMBEDDING_MODEL, RERANKER_MODEL
from organon.settings import Settings
from organon.setup_models import ModelFiles

RUNNER = CliRunner()


def test_api_command_matches_http(settings: Settings) -> None:
    body = json.dumps({"title": "Spanish", "language": "es"})
    result = RUNNER.invoke(app, ["api", "create_subject", "--json", body])
    assert result.exit_code == 0, result.output
    http = TestClient(create_app(settings)).post("/api/v1/create_subject", json=json.loads(body)).json()
    assert set(json.loads(result.stdout)) == set(http)
    listed = RUNNER.invoke(app, ["api", "list_subjects", "--json", "{}"])
    http_list = TestClient(create_app(settings)).post("/api/v1/list_subjects", json={}).json()
    assert json.loads(listed.stdout) == http_list


def test_api_command_prints_errors_and_exits_1(settings: Settings) -> None:
    result = RUNNER.invoke(app, ["api", "create_subject", "--json", '{"language": "e"}'])
    assert result.exit_code == 1
    fields = sorted(error["field"] for error in json.loads(result.stdout)["errors"])
    assert fields == ["language", "title"]


def test_api_command_unknown_operation(settings: Settings) -> None:
    result = RUNNER.invoke(app, ["api", "_test/clock", "--json", "{}"])
    assert result.exit_code == 1
    assert json.loads(result.stdout)["errors"][0]["code"] == "unknown_operation"


def test_setup_names_each_verified_model(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    installed: list[str] = []

    def fake_install(models_folder: Path, model: ModelFiles) -> Path:
        installed.append(model.name)
        return models_folder / model.revision

    monkeypatch.setattr(cli, "download_all", lambda home: ["speech"])
    monkeypatch.setattr(cli, "verify_all", lambda home: ["speech"])
    monkeypatch.setattr(cli, "install_model", fake_install)
    result = RUNNER.invoke(app, ["setup"])
    assert result.exit_code == 0
    assert result.stdout == f"speech ok\n{EMBEDDING_MODEL} ok\n"
    assert RUNNER.invoke(app, ["setup", "--reranker"]).exit_code == 0
    assert installed == [EMBEDDING_MODEL, EMBEDDING_MODEL, RERANKER_MODEL]


def test_help_lists_serve() -> None:
    assert "serve" in RUNNER.invoke(app, ["--help"]).stdout


CORPUS_TEXT = Path(__file__).resolve().parents[1] / "fixtures" / "corpus" / "es-quijote.md"


def _api(name: str, body: dict[str, object]) -> dict[str, object]:
    result = RUNNER.invoke(app, ["api", name, "--json", json.dumps(body)])
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


def test_api_command_runs_the_jobs_it_starts(settings: Settings) -> None:
    subject_id = _api("create_subject", {"title": "Spanish", "language": "es"})["subject_id"]
    added = _api(
        "add_source",
        {"subject_id": subject_id, "file_path": str(CORPUS_TEXT), "type": "text", "language": "es", "title": "Quijote"},
    )
    job = _api("get_job", {"job_id": added["job_id"]})
    assert job["state"] == "done", job


def test_api_command_sees_the_builtin_plugins(settings: Settings) -> None:
    plugins = _api("list_plugins", {})["plugins"]
    assert {"flashcard", "choice"} <= {plugin["plugin_id"] for plugin in plugins}
