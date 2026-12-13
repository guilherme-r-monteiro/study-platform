import shutil
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from organon.legacy import phase_c
from organon.legacy.groups import GROUP_NAMES
from pscpp.web.app import criar_app

REPO_ROOT = Path(__file__).resolve().parents[2]
BUILDER = REPO_ROOT / "tests" / "fixtures" / "legacy" / "build_legacy_db.py"
ROUTES = ("/api/hoje", "/api/planejamento", "/api/desempenho", "/api/acervo", "/api/simulados", "/api/info")
OK = 200

Answers = dict[str, tuple[int, object]]


def answers(db: Path, index: Path) -> Answers:
    with TestClient(criar_app(db, transcrever=False, caminho_indice=index)) as client:
        responses = {route: client.get(route) for route in ROUTES}
    return {route: (r.status_code, r.json() if r.status_code == OK else None) for route, r in responses.items()}


def test_routes_equal_before_and_after(tmp_path: Path) -> None:
    copied = tmp_path / "legacy.sqlite"
    reference = tmp_path / "reference.sqlite"
    subprocess.run([sys.executable, str(BUILDER), str(copied)], check=True)
    shutil.copyfile(copied, reference)
    index = tmp_path / "indice.sqlite"
    expected = answers(reference, index)
    assert all(status == OK for status, _ in expected.values()), expected
    for group in GROUP_NAMES:
        assert phase_c.copy_group(copied, group).ok, group
        got = answers(copied, index)
        assert [route for route in ROUTES if got[route] != expected[route]] == [], group
