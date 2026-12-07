import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from chapters import chapter_lines, read_chapters
from organon_worker import WorkerMethodError, register, run
from passages import build_passages, passage_lines, unit_line
from topics import Embed, topic_groups

from organon.setup_models import TOPIC_MODEL_NAME
from organon.speech.transcriber import ModelMissing, Segment, transcribe

TOPIC_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
TOPIC_ORIGIN = "topic_cut"
TOPIC_TITLE = "Topic {number}"
RANGE_ORIGIN = "page_range"
DEFAULT_LEAF_MIN_SECONDS = 300
LOW_PRIORITY = 10
STUB_FOLDER = Path(__file__).resolve().parents[1] / "fixtures" / "stub"

Lines = list[dict[str, object]]


def _lower_priority() -> None:
    if hasattr(os, "nice"):
        os.nice(max(0, LOW_PRIORITY - os.nice(0)))


def _stub_segments(raw_path: Path) -> list[Segment]:
    stub = STUB_FOLDER / f"{raw_path.name}.json"
    if not stub.is_file():
        raise WorkerMethodError("model_missing", "the request has no model_dir")
    return [Segment(*entry) for entry in json.loads(stub.read_text(encoding="utf-8"))]


def _segments(raw_path: Path, params: dict[str, object], language: str) -> list[Segment]:
    if not params.get("model_dir"):
        return _stub_segments(raw_path)
    try:
        return transcribe(raw_path, language, Path(str(params["model_dir"])), int(str(params["threads"])))
    except ModelMissing as error:
        raise WorkerMethodError("model_missing", str(error)) from error


def _embedder(params: dict[str, object]) -> Embed:
    def embed(texts: list[str]) -> list[list[float]]:
        from fastembed import TextEmbedding

        folder = Path(str(params["model_dir"])) / TOPIC_MODEL_NAME
        model = TextEmbedding(TOPIC_MODEL, specific_model_path=str(folder), threads=int(str(params["threads"])))
        return [vector.tolist() for vector in model.embed(texts)]

    return embed


def _topic_lines(groups: list[list[Segment]]) -> Lines:
    lines: Lines = []
    for index, group in enumerate(groups):
        ref = f"u{index}"
        title = TOPIC_TITLE.format(number=index + 1)
        lines.append(unit_line(ref, index, title, TOPIC_ORIGIN, group[0].start_s, group[-1].end_s))
        lines.extend(passage_lines(ref, group))
    return lines


def _range_lines(title: str, passages: list[Segment]) -> Lines:
    end_s = passages[-1].end_s if passages else 0.0
    return [unit_line("u0", 0, title, RANGE_ORIGIN, 0.0, end_s), *passage_lines("u0", passages)]


def INGEST(params: dict[str, object]) -> Lines:
    _lower_priority()
    raw_path = Path(str(params["raw_path"]))
    source = params.get("source") or {}
    segments = _segments(raw_path, params, str(source.get("language") or ""))
    chapters = read_chapters(raw_path)
    if chapters:
        return chapter_lines(chapters, segments)
    passages = build_passages(segments)
    leaf_min = float((params.get("params") or {}).get("leaf_min_seconds") or DEFAULT_LEAF_MIN_SECONDS)
    groups = topic_groups(passages, segments, leaf_min, _embedder(params))
    if groups:
        return _topic_lines(groups)
    return _range_lines(str(source.get("title") or raw_path.stem), passages)


register("ingest", INGEST)
run()
