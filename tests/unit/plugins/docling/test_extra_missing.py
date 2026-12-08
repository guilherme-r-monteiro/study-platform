import json
import sys
from pathlib import Path

import pytest

from docling_stubs import load_worker_module


def test_import_error_gives_extra_not_installed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import organon.plugins.index_file as index

    monkeypatch.syspath_prepend(str(index.REPOSITORY_ROOT / index.BUILTIN_FOLDER / "pdf-docling" / "worker"))
    import organon_worker

    monkeypatch.setitem(organon_worker._loop_state, "scheduled", True)
    monkeypatch.setitem(sys.modules, "docling", None)
    monkeypatch.setitem(sys.modules, "docling.document_converter", None)
    load_worker_module("ingest")
    request = {"id": 1, "method": "ingest", "params": {"raw_path": "x.pdf", "out_path": str(tmp_path / "out")}}
    error = organon_worker._reply_to(json.dumps(request))["error"]
    assert error["code"] == "extra_not_installed"
    assert 'pip install -e ".[docling]"' in error["message"]
