import json
from pathlib import Path

from typer.testing import CliRunner

from organon.cli import app
from organon.corpus.extraction_test import IngestorScore, choose
from organon.settings import Settings

CORPUS = Path(__file__).resolve().parents[1] / "fixtures" / "corpus"


def score(plugin_id: str, correct: int) -> IngestorScore:
    return IngestorScore(id=plugin_id, version="1.0.0", correct_headings=correct, expected_headings=17, seconds=1.0)


def test_only_pdf_installed_chooses_pdf(test_settings: Settings, tmp_path: Path) -> None:
    out = tmp_path / "extraction.json"
    done = CliRunner().invoke(app, ["corpus", "extraction-test", "--fixtures", str(CORPUS), "--out", str(out)])
    assert done.exit_code == 0, done.output
    result = json.loads(out.read_text(encoding="utf-8"))
    assert result["chosen"] == "pdf"
    assert result["fixtures"] == ["es-quijote-headings.pdf"]
    assert [(e["id"], e["correct_headings"], e["expected_headings"]) for e in result["ingestors"]] == [("pdf", 17, 17)]


def test_most_correct_headings_wins_and_a_tie_keeps_pdf() -> None:
    assert choose([score("aaa", 10), score("pdf", 10)]) == "pdf"
    assert choose([score("pdf", 9), score("pdf-docling", 10)]) == "pdf-docling"
