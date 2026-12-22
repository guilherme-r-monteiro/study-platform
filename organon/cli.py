import json
import os
import subprocess
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import httpx
import typer
import uvicorn
from pydantic import BaseModel, ValidationError

from organon.api.app import create_app, job_runner
from organon.api.error_shape import domain_errors, pydantic_errors
from organon.api.registry import OpContext, invoke, visible_operations
from organon.corpus.extraction_test import REPORT_DOC, report_markdown, run_extraction_test
from organon.errors import ErrorCode, NotFound, OrganonError
from organon.jobs.runner import track_started_jobs
from organon.kit import REPORT_FILE_NAME
from organon.kit.manifest import PluginKind
from organon.kit.new import TargetExists, new_plugin
from organon.kit.pack import pack_plugin
from organon.kit.report import Report
from organon.kit.runner import run_checks
from organon.legacy import phase_c
from organon.legacy.groups import GROUP_NAMES
from organon.plugins.builtin import register_builtins
from organon.plugins.index_file import REPOSITORY_ROOT, PluginIndex
from organon.settings import Settings, load_settings
from organon.setup_models import download_all, install_model, models_dir, models_to_install, verify_all

EXIT_CHECK_FAILED = 1
EXIT_USAGE = 2
MAIN_PORT = 8765
LEGACY_PORT = 8775
LEGACY_SCRIPT = "plataforma.py"
LEGACY_NO_BROWSER_FLAG = "--sem-navegador"
LEGACY_PORT_ENV = "PSCPP_PORTA"
LEGACY_READY_PATH = "/api/info"
LEGACY_START_LIMIT_SECONDS = 60
LEGACY_POLL_SECONDS = 0.25
LEGACY_STOP_LIMIT_SECONDS = 10
BROWSER_DELAY_SECONDS = 1.0

app = typer.Typer(name="organon", no_args_is_help=True, add_completion=False)
plugin_app = typer.Typer(name="plugin", no_args_is_help=True, help="Plugin kit: new, check, pack")
app.add_typer(plugin_app)
corpus_app = typer.Typer(name="corpus", no_args_is_help=True, help="Corpus tools")
app.add_typer(corpus_app)
legacy_app = typer.Typer(name="legacy", no_args_is_help=True, help="Phase C copy of the existing tables")
app.add_typer(legacy_app)
DatabaseOption = Annotated[Path, typer.Option("--db", help="Database file of the existing installation")]
GroupOption = Annotated[str, typer.Option("--group", help="Group of tables: " + ", ".join(GROUP_NAMES))]


def _fail(errors: dict[str, list[dict[str, object]]]) -> None:
    typer.echo(json.dumps(errors))
    raise typer.Exit(code=1)


@app.command()
def serve(port: Annotated[int | None, typer.Option(help="Port on 127.0.0.1")] = None) -> None:
    settings = load_settings()
    if port is not None:
        settings = settings.model_copy(update={"port": port})
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port)


def legacy_command() -> list[str]:
    return [sys.executable, LEGACY_SCRIPT, LEGACY_NO_BROWSER_FLAG]


def _legacy_answers(port: int) -> bool:
    try:
        return httpx.get(f"http://127.0.0.1:{port}{LEGACY_READY_PATH}", timeout=2).status_code == 200
    except httpx.HTTPError:
        return False


def _wait_for_legacy(child: subprocess.Popen[bytes], port: int) -> bool:
    deadline = time.monotonic() + LEGACY_START_LIMIT_SECONDS
    while time.monotonic() < deadline and child.poll() is None:
        if _legacy_answers(port):
            return True
        time.sleep(LEGACY_POLL_SECONDS)
    return False


def _stop_server_when_child_exits(child: subprocess.Popen[bytes], server: uvicorn.Server) -> None:
    child.wait()
    server.should_exit = True


def _stop_child(child: subprocess.Popen[bytes]) -> None:
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(LEGACY_STOP_LIMIT_SECONDS)
        except subprocess.TimeoutExpired:
            child.kill()


def run_start_all(settings: Settings, legacy_port: int, command: list[str], open_browser: bool) -> int:
    child = subprocess.Popen(
        command, cwd=REPOSITORY_ROOT, env={**os.environ, LEGACY_PORT_ENV: str(legacy_port)}
    )
    try:
        if not _wait_for_legacy(child, legacy_port):
            typer.echo(json.dumps({"errors": [{"field": None, "code": "legacy_not_ready", "message": "The existing server did not start."}]}))
            return EXIT_CHECK_FAILED
        with_legacy = settings.model_copy(update={"legacy_port": legacy_port})
        server = uvicorn.Server(uvicorn.Config(create_app(with_legacy), host=settings.host, port=settings.port))
        threading.Thread(target=_stop_server_when_child_exits, args=(child, server), daemon=True).start()
        if open_browser:
            threading.Timer(BROWSER_DELAY_SECONDS, webbrowser.open, [f"http://{settings.host}:{settings.port}/"]).start()
        server.run()
    finally:
        _stop_child(child)
    return EXIT_CHECK_FAILED


@app.command("start-all")
def start_all(
    port: Annotated[int, typer.Option(help="Organon port on 127.0.0.1")] = MAIN_PORT,
    legacy_port: Annotated[int, typer.Option(help="Existing server port on 127.0.0.1")] = LEGACY_PORT,
    no_browser: Annotated[bool, typer.Option("--no-browser", help="Do not open the browser")] = False,
) -> None:
    settings = load_settings().model_copy(update={"port": port})
    raise typer.Exit(code=run_start_all(settings, legacy_port, legacy_command(), not no_browser))


@app.command()
def setup(
    reranker: Annotated[bool, typer.Option("--reranker", help="Also download the reranker model")] = False,
) -> None:
    home = load_settings().home
    try:
        download_all(home)
        verified = verify_all(home)
        extra = models_to_install(reranker)
        for model in extra:
            install_model(models_dir(home), model)
    except OrganonError as error:
        _fail(domain_errors(error))
        return
    for name in verified + [model.name for model in extra]:
        typer.echo(f"{name} ok")


@app.command()
def api(
    name: Annotated[str, typer.Argument(help="Operation name")],
    body: Annotated[str, typer.Option("--json", help="JSON body of the operation")] = "{}",
) -> None:
    settings = load_settings()
    specs = {spec.name: spec for spec in visible_operations(settings.test_mode)}
    try:
        if name not in specs:
            raise NotFound(code=ErrorCode.UNKNOWN_OPERATION, message=f"no operation {name}")
        spec = specs[name]
        register_builtins(PluginIndex(settings.home), REPOSITORY_ROOT)
        runner = job_runner(settings)
        with track_started_jobs() as started:
            result = invoke(spec, spec.input_model.model_validate_json(body), OpContext(settings, runner))
            typer.echo(result.model_dump_json())
            runner.run_started(started)
    except ValidationError as error:
        _fail(pydantic_errors(error))
        return
    except OrganonError as error:
        _fail(domain_errors(error))


@corpus_app.command("extraction-test")
def corpus_extraction_test(
    fixtures: Annotated[Path, typer.Option(help="Folder of the fixture corpus")],
    out: Annotated[Path, typer.Option(help="Result file")],
    write_doc: Annotated[bool, typer.Option("--write-doc", help=f"Write {REPORT_DOC} also")] = False,
) -> None:
    try:
        result = run_extraction_test(load_settings(), fixtures)
    except OrganonError as error:
        _fail(domain_errors(error))
        return
    out.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
    if write_doc:
        (REPOSITORY_ROOT / REPORT_DOC).write_text(report_markdown(result), encoding="utf-8")
    typer.echo(result.model_dump_json())


def _report_json(report: Report) -> str:
    return json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False)


def _check_and_write(folder: Path, report_path: Path) -> Report:
    report = run_checks(folder)
    report_path.write_text(_report_json(report) + "\n", encoding="utf-8")
    return report


@plugin_app.command("new")
def plugin_new(
    kind: Annotated[PluginKind, typer.Option(help="Plugin kind")],
    plugin_id: Annotated[str, typer.Option("--id", help="Plugin id, kebab-case")],
    dest: Annotated[Path, typer.Option(help="Folder that gets the new plugin folder")] = Path(),
) -> None:
    try:
        target = new_plugin(kind, plugin_id, dest)
    except TargetExists as error:
        typer.echo(json.dumps({"errors": [{"field": "id", "code": "duplicate", "message": str(error)}]}))
        raise typer.Exit(code=EXIT_USAGE) from error
    typer.echo(json.dumps({"folder": str(target)}))


@plugin_app.command("check")
def plugin_check(
    folder: Annotated[Path, typer.Argument(help="Plugin folder")],
    report: Annotated[Path | None, typer.Option(help="Report file; default <folder>/check-report.json")] = None,
) -> None:
    result = _check_and_write(folder, report or folder / REPORT_FILE_NAME)
    typer.echo(_report_json(result))
    if not result.passed:
        raise typer.Exit(code=EXIT_CHECK_FAILED)


@plugin_app.command("pack")
def plugin_pack(
    folder: Annotated[Path, typer.Argument(help="Plugin folder")],
    out: Annotated[Path, typer.Option(help="Folder for the archive")] = Path(),
) -> None:
    report = _check_and_write(folder, folder / REPORT_FILE_NAME)
    if not report.passed:
        typer.echo(_report_json(report))
        raise typer.Exit(code=EXIT_CHECK_FAILED)
    packed = pack_plugin(folder, out)
    typer.echo(json.dumps({"archive": str(packed.archive), "sha256": packed.sha256}))


def _guarded(db: Path) -> Path:
    phase_c.guard_database(db, load_settings().test_mode)
    return db


def _legacy_result[ReportT: BaseModel](run: Callable[[], ReportT], passed: Callable[[ReportT], bool]) -> None:
    try:
        result = run()
    except OrganonError as error:
        _fail(domain_errors(error))
        return
    typer.echo(result.model_dump_json(indent=2))
    if not passed(result):
        raise typer.Exit(code=EXIT_CHECK_FAILED)


@legacy_app.command("plan")
def legacy_plan(db: DatabaseOption) -> None:
    _legacy_result(lambda: phase_c.plan(_guarded(db)), lambda _: True)


@legacy_app.command("copy")
def legacy_copy(db: DatabaseOption, group: GroupOption) -> None:
    _legacy_result(lambda: phase_c.copy_group(_guarded(db), group), lambda report: report.ok)


@legacy_app.command("verify")
def legacy_verify(db: DatabaseOption, group: GroupOption) -> None:
    _legacy_result(lambda: phase_c.verify_group(_guarded(db), group), lambda report: report.ok)


@legacy_app.command("write-check")
def legacy_write_check(db: DatabaseOption, group: GroupOption) -> None:
    _legacy_result(lambda: phase_c.write_check(_guarded(db), group), lambda report: report.passed())


@legacy_app.command("undo")
def legacy_undo(db: DatabaseOption, group: GroupOption) -> None:
    _legacy_result(lambda: phase_c.undo_group(_guarded(db), group), lambda report: report.ok)
