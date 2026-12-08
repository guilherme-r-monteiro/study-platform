import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

TOOL = Path(__file__).resolve().parents[3] / "tools" / "retrieval_test.py"
CHOSEN = "intfloat/multilingual-e5-large"


def load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location("retrieval_test", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_inputs(folder: Path) -> tuple[Path, Path]:
    queries = folder / "queries.json"
    corpus = folder / "corpus.md"
    queries.write_text(
        json.dumps([{"query": "molino", "expect_contains": "molino"}]), encoding="utf-8"
    )
    corpus.write_text("# Uno\n\nUn molino de viento.\n", encoding="utf-8")
    return queries, corpus


def run(
    tool: ModuleType, monkeypatch: pytest.MonkeyPatch, folder: Path, *extra: str
) -> list[str]:
    queries, corpus = write_inputs(folder)
    measured: list[str] = []

    def fake_isolated(
        spec: object, found: list[object], passages: list[object], cache: str
    ) -> object:
        measured.append(spec.id)
        return tool.VariantResult(
            spec.id, spec.model, 1, 1, 1.0, 0.0, 0.0, tool.Status.OK, spec.reranker
        )

    monkeypatch.setattr(tool, "isolated", fake_isolated)
    monkeypatch.setattr(
        "sys.argv",
        [
            "retrieval_test",
            "--queries",
            str(queries),
            "--corpus",
            str(corpus),
            "--out",
            str(folder / "out.json"),
            *extra,
        ],
    )
    assert tool.main() == 0
    return measured


def test_current_report_rechecks_only_the_chosen_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = load_tool()
    queries, corpus = write_inputs(tmp_path)
    report = tmp_path / "report.json"
    report.write_text(
        json.dumps(
            {
                "inputs": tool.inputs_digest(queries, [corpus]),
                "chosen": {"model": CHOSEN},
            }
        )
    )
    monkeypatch.setattr(tool, "REPORT_FILE", report)
    assert run(tool, monkeypatch, tmp_path) == ["c"]
    out = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))
    assert out["chosen"]["model"] == CHOSEN and out["variants"][0]["model"] == CHOSEN
    assert run(tool, monkeypatch, tmp_path, "--all") == ["a", "b", "c", "d", "e"]


def test_changed_inputs_measure_every_variant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = load_tool()
    report = tmp_path / "report.json"
    report.write_text(json.dumps({"inputs": "old", "chosen": {"model": CHOSEN}}))
    monkeypatch.setattr(tool, "REPORT_FILE", report)
    assert run(tool, monkeypatch, tmp_path) == ["a", "b", "c", "d", "e"]
