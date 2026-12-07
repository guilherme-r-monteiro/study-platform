import json
import tempfile
import time
from pathlib import Path

from pydantic import BaseModel

from organon.corpus.ingestor_choice import FALLBACK_PDF_INGESTOR, PDF_EXTENSION, PluginInfo, installed_plugins
from organon.corpus.pipeline import read_lines
from organon.corpus.size_rules import apply_size_rules
from organon.corpus.structure import CorpusParams, Node, build_tree
from organon.errors import ErrorCode, NotFound
from organon.plugins.builtin import register_builtins
from organon.plugins.index_file import REPOSITORY_ROOT, PluginIndex
from organon.plugins.workers import WorkerMethod, close_pool, pool_for
from organon.settings import Settings

FIXTURE = "es-quijote-headings.pdf"
ORACLE = Path("expected") / "es-quijote-headings-pdf.json"
REPORT_DOC = Path("docs") / "analises" / "extraction-test-pdf.md"
LEAF_MIN_WORDS = 50
SECONDS_DIGITS = 2


class IngestorScore(BaseModel):
    id: str
    version: str
    correct_headings: int
    expected_headings: int
    seconds: float


class ExtractionResult(BaseModel):
    fixtures: list[str]
    ingestors: list[IngestorScore]
    chosen: str


def choose(scores: list[IngestorScore]) -> str:
    return max(scores, key=lambda score: (score.correct_headings, score.id == FALLBACK_PDF_INGESTOR)).id


def _expected_headings(fixtures: Path) -> set[str]:
    oracle = json.loads((fixtures / ORACLE).read_text(encoding="utf-8"))
    return {*oracle["leaf_titles"], *oracle["parents"].values()}


def _titles(nodes: tuple[Node, ...]) -> set[str]:
    return {title for node in nodes for title in (node.title, *_titles(node.children))}


def _score(settings: Settings, plugin: PluginInfo, fixtures: Path, expected: set[str]) -> IngestorScore:
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="organon-extraction-") as out_dir:
        out_path = Path(out_dir) / "ingest.jsonl"
        params = {
            "raw_path": str((fixtures / FIXTURE).resolve()),
            "source": {"source_id": FIXTURE, "title": FIXTURE, "type": "pdf", "language": "es"},
            "params": {"numbering_patterns": []},
            "out_path": str(out_path),
        }
        pool_for(settings.home).call(plugin.plugin_id, plugin.version, WorkerMethod.INGEST, params)
        tree = apply_size_rules(build_tree(read_lines(out_path)), CorpusParams(leaf_min_words=LEAF_MIN_WORDS))
    return IngestorScore(
        id=plugin.plugin_id,
        version=plugin.version,
        correct_headings=len(_titles(tree.roots) & expected),
        expected_headings=len(expected),
        seconds=round(time.monotonic() - started, SECONDS_DIGITS),
    )


def run_extraction_test(settings: Settings, fixtures: Path) -> ExtractionResult:
    register_builtins(PluginIndex(settings.home), REPOSITORY_ROOT)
    readers = {
        plugin.plugin_id: plugin
        for plugin in installed_plugins(settings.home)
        if plugin.confirmed_ingestor and PDF_EXTENSION in plugin.extensions
    }
    if not readers:
        raise NotFound(ErrorCode.UNKNOWN_PLUGIN, "no confirmed PDF ingestor", "ingestor")
    expected = _expected_headings(fixtures)
    try:
        scores = [_score(settings, plugin, fixtures, expected) for plugin in readers.values()]
    finally:
        close_pool(settings.home)
    return ExtractionResult(fixtures=[FIXTURE], ingestors=scores, chosen=choose(scores))


def report_markdown(result: ExtractionResult) -> str:
    rows = "".join(
        f"| {s.id} | {s.version} | {s.correct_headings} | {s.expected_headings} | {s.seconds} |\n"
        for s in result.ingestors
    )
    return (
        "# Extraction test: PDF ingestors\n\n"
        "The command `organon corpus extraction-test --write-doc` writes this file.\n\n"
        f"Fixtures: {', '.join(f'`{name}`' for name in result.fixtures)}.\n\n"
        "| Ingestor | Version | Correct headings | Expected headings | Seconds |\n"
        "|---|---|---|---|---|\n"
        f"{rows}\n"
        f"Chosen ingestor: `{result.chosen}`.\n"
    )
