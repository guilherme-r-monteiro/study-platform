import json
import logging
import secrets
import shutil
import sqlite3
import tempfile
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from jsonschema import Draft202012Validator
from pydantic import BaseModel, JsonValue, ValidationError

from organon import clock
from organon.corpus.citations import require_cited_passages_kept
from organon.corpus.edits import load_edits, replay
from organon.corpus.hooks import run_after_ingest
from organon.corpus.ingestor_choice import choose_ingestor, default_warnings, installed_plugins
from organon.corpus.params import load_params
from organon.corpus.report import IngestReport, ReportError, build_report, failed_report
from organon.corpus.size_rules import apply_size_rules
from organon.corpus.stable_ids import (
    UnitRow,
    assign_passage_ids,
    assign_unit_ids,
    unit_rows,
)
from organon.corpus.structure import (
    CorpusParams,
    FigureLine,
    IngestLine,
    IngestWarning,
    LineKind,
    PassageLine,
    UnitLine,
    UnitTree,
    build_tree,
    fallback_ranges,
    needs_fallback,
)
from organon.corpus.unit_store import require_source, write_tree
from organon.errors import ErrorCode, Invalid, NotFound, OrganonError
from organon.kit.files import contract_validator
from organon.plugins.index_file import PluginIndex, PluginState
from organon.plugins.workers import WorkerMethod, pool_for
from organon.settings import Settings, load_settings
from organon.setup_models import models_dir
from organon.store.db import subject_dir

INGEST_JOB = "ingest"
OUTPUT_SCHEMA = "ingestor-output.schema.json"
RUN_ID_PREFIX = "run-"
RUN_ID_BYTES = 6
OUT_FILE_NAME = "ingest.jsonl"
LINES_FIELD = "lines"
FIGURE_FOLDER = "figures"
FIGURE_SUFFIX = ".png"
FILES_FOLDER = "files"
VERSION_FIELD = "ingestor_version"
TEXT_LAYER_PARAM = "corpus.text_layer."

LOGGER = logging.getLogger(__name__)


class IngestJobArgs(BaseModel):
    subject_id: str
    source_id: str
    ingestor: str | None = None


class IngestResult(BaseModel):
    source_id: str
    ingestor: str
    ingestor_version: str
    leaf_count: int


def _violation(number: int, message: str) -> Invalid:
    return Invalid(
        ErrorCode.SCHEMA_VIOLATION, f"ingestor output line {number}: {message}"
    )


def _model(data: dict[str, JsonValue]) -> IngestLine:
    kind = LineKind(str(data["kind"]))
    if kind == LineKind.UNIT:
        return UnitLine.model_validate(data)
    if kind == LineKind.PASSAGE:
        return PassageLine.model_validate(data)
    if kind == LineKind.FIGURE:
        return FigureLine.model_validate(data)
    return IngestWarning.model_validate(data)


def _typed(number: int, data: dict[str, JsonValue]) -> IngestLine:
    try:
        return _model(data)
    except ValidationError as error:
        first = error.errors()[0]
        where = "/".join(str(part) for part in first["loc"])
        raise _violation(number, f"/{where}: {first['msg']}") from error


def _parsed(number: int, raw: str, validator: Draft202012Validator) -> IngestLine:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as error:
        raise _violation(number, f"not JSON: {error.msg}") from error
    problems = sorted(
        validator.iter_errors(data), key=lambda error: list(error.absolute_path)
    )
    if problems:
        where = "/".join(str(part) for part in problems[0].absolute_path)
        raise _violation(number, f"/{where}: {problems[0].message}")
    return _typed(number, data)


def read_lines(out_path: Path) -> list[IngestLine]:
    validator = contract_validator(OUTPUT_SCHEMA)
    raw_lines = (
        out_path.read_text(encoding="utf-8").splitlines() if out_path.exists() else []
    )
    return [
        _parsed(number, raw, validator)
        for number, raw in enumerate(raw_lines, start=1)
        if raw.strip()
    ]


def _confirmed_version(home: Path, plugin_id: str) -> str:
    confirmed = [
        entry
        for entry in PluginIndex(home).versions(plugin_id)
        if entry.state == PluginState.CONFIRMED
    ]
    if not confirmed:
        raise NotFound(
            ErrorCode.UNKNOWN_PLUGIN, f"no confirmed plugin {plugin_id}", "ingestor"
        )
    return confirmed[-1].version


def _raw_file(folder: Path, source: sqlite3.Row) -> Path:
    if not source["raw_path"]:
        raise Invalid(
            ErrorCode.FILE_NOT_FOUND,
            f"source {source['id']} has no raw file",
            "source_id",
        )
    return folder / source["raw_path"]


def _text_layer(conn: sqlite3.Connection, sha256: str | None) -> dict[str, JsonValue]:
    row = conn.execute("SELECT value_json FROM param WHERE key = ?", (f"{TEXT_LAYER_PARAM}{sha256}",)).fetchone()
    return {"text_layer_path": json.loads(row["value_json"])} if row else {}


def _worker_params(
    raw_path: Path, source: sqlite3.Row, params: CorpusParams, layer: dict[str, JsonValue], out_path: Path
) -> dict[str, JsonValue]:
    return {
        "raw_path": str(raw_path.resolve()),
        "source": {
            "source_id": source["id"],
            "title": source["title"],
            "type": source["type"],
            "language": source["language"],
        },
        "params": {
            "numbering_patterns": list(params.numbering_patterns),
            "leaf_min_seconds": params.leaf_min_seconds,
            **layer,
        },
        "out_path": str(out_path),
    }


def _host_params(home: Path) -> dict[str, JsonValue]:
    return {"model_dir": str(models_dir(home)), "threads": load_settings().job_threads}


def _ingest_lines(
    home: Path,
    plugin_id: str,
    version: str,
    worker_params: Callable[[Path], dict[str, JsonValue]],
    out_dir: Path,
) -> tuple[list[IngestLine], str]:
    out_path = out_dir / OUT_FILE_NAME
    reply = pool_for(home).call(
        plugin_id, version, WorkerMethod.INGEST, worker_params(out_path)
    )
    reported = reply.get(VERSION_FIELD)
    return read_lines(out_path), reported if isinstance(
        reported, str
    ) and reported else version


def _figure_source(out_dir: Path, file: str) -> Path:
    path = (out_dir / file).resolve()
    if not (path.is_relative_to(out_dir.resolve()) and path.suffix == FIGURE_SUFFIX and path.is_file()):
        raise Invalid(
            ErrorCode.SCHEMA_VIOLATION,
            f"figure file {file} is not a PNG file in the ingestor output folder",
        )
    return path


def _stored_figures(
    lines: list[IngestLine], out_dir: Path, source_id: str
) -> tuple[list[IngestLine], dict[str, Path]]:
    copies: dict[str, Path] = {}
    stored: list[IngestLine] = []
    for line in lines:
        if isinstance(line, FigureLine):
            name = f"{FIGURE_FOLDER}/{source_id}/{len(copies) + 1}{FIGURE_SUFFIX}"
            copies[name] = _figure_source(out_dir, line.file)
            line = line.model_copy(update={"file": name})
        stored.append(line)
    return stored, copies


def _copy_figures(folder: Path, source_id: str, copies: dict[str, Path]) -> None:
    files = folder / FILES_FOLDER
    shutil.rmtree(files / FIGURE_FOLDER / source_id, ignore_errors=True)
    for name, path in copies.items():
        (files / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, files / name)


def detect(
    source_id: str,
    lines: list[IngestLine],
    params: CorpusParams,
    previous: list[UnitRow],
) -> UnitTree:
    tree = build_tree(lines)
    if needs_fallback(tree):
        ranges = fallback_ranges(tree.roots[0].passages, params)
        tree = replace(ranges, warnings=(*tree.warnings, *ranges.warnings))
    sized = assign_passage_ids(apply_size_rules(tree, params), source_id)
    return assign_unit_ids(sized, previous)


def previous_detection(conn: sqlite3.Connection, source_id: str) -> list[UnitRow]:
    row = conn.execute(
        "SELECT detected_json FROM ingest_run WHERE source_id = ? AND detected_json IS NOT NULL"
        " ORDER BY started_at DESC, rowid DESC LIMIT 1",
        (source_id,),
    ).fetchone()
    if row is None:
        return []
    return [
        UnitRow(
            item["unit_id"],
            tuple(item["title_path"]),
            item["locator_start"],
            item["locator_end"],
        )
        for item in json.loads(row["detected_json"])
    ]


def _detected_json(rows: list[UnitRow]) -> str:
    return json.dumps(
        [
            {
                "unit_id": r.unit_id,
                "title_path": list(r.title_path),
                "locator_start": r.locator_start,
                "locator_end": r.locator_end,
            }
            for r in rows
        ],
        ensure_ascii=False,
    )


def _insert_run(
    conn: sqlite3.Connection, report: IngestReport, detected_json: str | None
) -> None:
    conn.execute(
        "INSERT INTO ingest_run (id, source_id, ingestor, ingestor_version, started_at, ended_at, state, report_json,"
        " detected_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            RUN_ID_PREFIX + secrets.token_hex(RUN_ID_BYTES),
            report.source_id,
            report.ingestor,
            report.ingestor_version,
            report.started_at,
            report.ended_at,
            report.state,
            report.model_dump_json(),
            detected_json,
        ),
    )


def _record_failure(
    conn: sqlite3.Connection,
    source_id: str,
    ingestor: str | None,
    version: str | None,
    started_at: datetime,
    error: OrganonError,
) -> None:
    conn.rollback()
    report = failed_report(
        source_id,
        ingestor,
        version,
        started_at,
        clock.now(),
        ReportError(code=error.code, message=error.message),
    )
    _insert_run(conn, report, None)
    conn.commit()


def _store(
    conn: sqlite3.Connection,
    source_id: str,
    params: CorpusParams,
    lines: list[IngestLine],
    plugin_id: str,
    version: str,
    started_at: datetime,
    folder: Path,
    figures: dict[str, Path],
) -> IngestReport:
    previous = previous_detection(conn, source_id)
    detected = detect(source_id, lines, params, previous)
    tree = replay(detected, load_edits(conn, source_id))
    report = build_report(
        source_id, lines, tree, plugin_id, version, started_at, clock.now()
    )
    require_cited_passages_kept(conn, source_id, tree)
    _copy_figures(folder, source_id, figures)
    write_tree(conn, source_id, tree)
    _insert_run(conn, report, _detected_json(unit_rows(detected)))
    conn.commit()
    return report


def _ingest(
    conn: sqlite3.Connection,
    folder: Path,
    source: sqlite3.Row,
    params: CorpusParams,
    plugin_id: str,
    version: str,
    choice_warnings: list[IngestWarning],
    started_at: datetime,
) -> IngestResult:
    home = folder.parents[1]
    raw_path = _raw_file(folder, source)
    layer = _text_layer(conn, source["sha256"])
    with tempfile.TemporaryDirectory(prefix="organon-ingest-") as out_name:
        out_dir = Path(out_name)
        lines, version = _ingest_lines(
            home,
            plugin_id,
            version,
            lambda out: _worker_params(raw_path, source, params, layer, out) | _host_params(home),
            out_dir,
        )
        lines, figures = _stored_figures([*lines, *choice_warnings], out_dir, source["id"])
        report = _store(conn, source["id"], params, lines, plugin_id, version, started_at, folder, figures)
    return IngestResult(
        source_id=source["id"],
        ingestor=plugin_id,
        ingestor_version=version,
        leaf_count=report.leaf_count,
    )


def _typed_failure(error: Exception) -> OrganonError:
    if isinstance(error, OrganonError):
        return error
    return OrganonError(
        ErrorCode.INGEST_FAILED, f"ingest failed with {type(error).__name__}"
    )


def run_ingest(
    conn: sqlite3.Connection, folder: Path, source_id: str, forced_ingestor: str | None
) -> IngestResult:
    source = require_source(conn, source_id)
    started_at = clock.now()
    plugin_id, version = forced_ingestor, None
    try:
        home = folder.parents[1]
        params = load_params(conn)
        plugins = installed_plugins(home)
        plugin_id = choose_ingestor(source, forced_ingestor, plugins, params)
        version = _confirmed_version(home, plugin_id)
        warnings = default_warnings(source, forced_ingestor, plugin_id, plugins, params)
        result = _ingest(
            conn, folder, source, params, plugin_id, version, warnings, started_at
        )
    except Exception as error:
        failure = _typed_failure(error)
        LOGGER.warning(
            "ingest failed",
            extra={"source_id": source_id, "code": failure.code},
            exc_info=error,
        )
        _record_failure(conn, source_id, plugin_id, version, started_at, failure)
        raise failure from error
    run_after_ingest(conn, source_id)
    return result


def database_folder(conn: sqlite3.Connection) -> Path:
    return Path(conn.execute("PRAGMA database_list").fetchone()["file"]).parent


def ingest_job(
    settings: Settings,
    conn: sqlite3.Connection,
    args: JsonValue,
    report_progress: Callable[[float], None],
) -> JsonValue:
    job_args = IngestJobArgs.model_validate(args)
    folder = subject_dir(settings.home, job_args.subject_id)
    return run_ingest(conn, folder, job_args.source_id, job_args.ingestor).model_dump()
