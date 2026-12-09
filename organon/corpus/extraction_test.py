import json
import re
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, JsonValue

from organon.corpus.ingestor_choice import FALLBACK_PDF_INGESTOR, PDF_EXTENSION, PluginInfo, installed_plugins
from organon.corpus.pipeline import read_lines
from organon.corpus.size_rules import apply_size_rules
from organon.corpus.structure import CorpusParams, Node, UnitTree, build_tree
from organon.errors import ErrorCode, NotFound
from organon.plugins.builtin import register_builtins
from organon.plugins.index_file import REPOSITORY_ROOT, PluginIndex
from organon.plugins.workers import WorkerMethod, close_pool, pool_for
from organon.settings import Settings
from organon.setup_models import models_dir

FIXTURE = "es-quijote-headings.pdf"
ORACLE = Path("expected") / "es-quijote-headings-pdf.json"
REPORT_DOC = Path("docs") / "analises" / "extraction-test-pdf.md"
FORMULA_FOLDER = "formulas"
FORMULA_FIXTURE = "formulas.pdf"
FORMULA_ORACLE = "expected.json"
LEAF_MIN_WORDS = 50
FORMULA_LEAF_MIN_WORDS = 1
SECONDS_DIGITS = 2


class IngestorScore(BaseModel):
    id: str
    version: str
    correct_headings: int
    expected_headings: int
    formulas_found: int = 0
    expected_formulas: int = 0
    seconds: float


class ExtractionResult(BaseModel):
    fixtures: list[str]
    ingestors: list[IngestorScore]
    chosen: str


def choose(scores: list[IngestorScore]) -> str:
    return max(
        scores,
        key=lambda score: (score.correct_headings, score.formulas_found, score.id == FALLBACK_PDF_INGESTOR),
    ).id


@dataclass(frozen=True)
class Fixture:
    path: Path
    headings: frozenset[str]
    formula_patterns: tuple[str, ...] = ()
    leaf_min_words: int = LEAF_MIN_WORDS


def _read(path: Path) -> dict[str, JsonValue]:
    return json.loads(path.read_text(encoding="utf-8"))


def _fixtures(corpus: Path) -> list[Fixture]:
    headings = _read(corpus / ORACLE)
    formulas = corpus.resolve().parent / FORMULA_FOLDER
    wanted = _read(formulas / FORMULA_ORACLE)
    return [
        Fixture(corpus / FIXTURE, frozenset({*headings["leaf_titles"], *headings["parents"].values()})),
        Fixture(
            formulas / FORMULA_FIXTURE,
            frozenset(wanted["leaf_titles"]),
            tuple(wanted["formula_patterns"]),
            FORMULA_LEAF_MIN_WORDS,
        ),
    ]


def _titles(nodes: tuple[Node, ...]) -> set[str]:
    return {title for node in nodes for title in (node.title, *_titles(node.children))}


def _tree(settings: Settings, plugin: PluginInfo, fixture: Fixture) -> UnitTree:
    with tempfile.TemporaryDirectory(prefix="organon-extraction-") as out_dir:
        out_path = Path(out_dir) / "ingest.jsonl"
        params = {
            "raw_path": str(fixture.path.resolve()),
            "source": {"source_id": fixture.path.name, "title": fixture.path.name, "type": "pdf", "language": "es"},
            "params": {"numbering_patterns": []},
            "out_path": str(out_path),
            "model_dir": str(models_dir(settings.home)),
            "threads": settings.job_threads,
        }
        pool_for(settings.home).call(plugin.plugin_id, plugin.version, WorkerMethod.INGEST, params)
        return apply_size_rules(build_tree(read_lines(out_path)), CorpusParams(leaf_min_words=fixture.leaf_min_words))


def _formulas_found(tree: UnitTree, patterns: tuple[str, ...]) -> int:
    text = "\n".join(passage.text for leaf in tree.leaves() for passage in leaf.passages)
    return sum(bool(re.search(pattern, text)) for pattern in patterns)


def _score(settings: Settings, plugin: PluginInfo, fixtures: list[Fixture]) -> IngestorScore:
    started = time.monotonic()
    read = [(fixture, _tree(settings, plugin, fixture)) for fixture in fixtures]
    return IngestorScore(
        id=plugin.plugin_id,
        version=plugin.version,
        correct_headings=sum(len(_titles(tree.roots) & fixture.headings) for fixture, tree in read),
        expected_headings=sum(len(fixture.headings) for fixture in fixtures),
        formulas_found=sum(_formulas_found(tree, fixture.formula_patterns) for fixture, tree in read),
        expected_formulas=sum(len(fixture.formula_patterns) for fixture in fixtures),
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
    sources = _fixtures(fixtures)
    try:
        scores = [_score(settings, plugin, sources) for plugin in readers.values()]
    finally:
        close_pool(settings.home)
    return ExtractionResult(fixtures=[source.path.name for source in sources], ingestors=scores, chosen=choose(scores))


def report_markdown(result: ExtractionResult) -> str:
    rows = "".join(
        f"| {s.id} | {s.version} | {s.correct_headings} | {s.expected_headings} | {s.formulas_found} "
        f"| {s.expected_formulas} | {s.seconds} |\n"
        for s in result.ingestors
    )
    return (
        "# Extraction test: PDF ingestors\n\n"
        "The command `organon corpus extraction-test --write-doc` writes this file.\n\n"
        f"Fixtures: {', '.join(f'`{name}`' for name in result.fixtures)}.\n\n"
        "| Ingestor | Version | Correct headings | Expected headings | Formulas found | Expected formulas | Seconds |\n"
        "|---|---|---|---|---|---|---|\n"
        f"{rows}\n"
        "The chosen ingestor has the most correct headings, then the most formulas. A tie keeps `pdf`.\n\n"
        f"Chosen ingestor: `{result.chosen}`.\n"
    )
