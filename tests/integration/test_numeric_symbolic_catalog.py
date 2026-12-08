import pytest
from fastapi.testclient import TestClient

from organon.kit.report import CheckStatus
from organon.kit.runner import run_checks
from organon.plugins.files import BUILTIN_PLUGINS_DIR

PLUGIN_IDS = ("numeric", "symbolic")


def test_core_types_in_catalog(client: TestClient) -> None:
    subject_id = client.post("/api/v1/create_subject", json={"title": "Physics", "language": "en"}).json()["subject_id"]
    path = {"subject_id": subject_id, "path_id": "p-phys"}
    assert client.post("/api/v1/_test/create_path_row", json={**path, "title": "Physics"}).status_code == 200
    catalog = {item["type"]: item for item in client.post("/api/v1/get_item_types", json=path).json()["item_types"]}
    assert catalog["numeric@1"]["grade"] == {"recipe": "numeric"}
    assert catalog["symbolic@1"]["grade"] == {"recipe": "symbolic"}
    assert "tolerance" in catalog["numeric@1"]["schemas"]["answer"]["properties"]
    assert "form" in catalog["symbolic@1"]["schemas"]["answer"]["properties"]


@pytest.mark.parametrize("plugin_id", PLUGIN_IDS)
def test_each_plugin_passes_kit_check_with_one_check_per_fixture(plugin_id: str) -> None:
    report = run_checks(BUILTIN_PLUGINS_DIR / plugin_id)
    assert [check for check in report.checks if check.status != CheckStatus.PASSED] == []
    assert len([check for check in report.checks if check.id.startswith("grade")]) >= 7
