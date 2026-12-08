import json
from pathlib import Path
from typing import Annotated

import typer
import uvicorn
from pydantic import ValidationError

from organon.api.app import create_app
from organon.api.error_shape import domain_errors, pydantic_errors
from organon.api.registry import OpContext, invoke, visible_operations
from organon.corpus.extraction_test import REPORT_DOC, report_markdown, run_extraction_test
from organon.errors import ErrorCode, NotFound, OrganonError
from organon.jobs.runner import JobRunner
from organon.kit import REPORT_FILE_NAME
from organon.kit.manifest import PluginKind
from organon.kit.new import TargetExists, new_plugin
from organon.kit.pack import pack_plugin
from organon.kit.report import Report
from organon.kit.runner import run_checks
from organon.plugins.index_file import REPOSITORY_ROOT
from organon.settings import load_settings
from organon.setup_models import download_all, install_model, models_dir, models_to_install, verify_all

EXIT_CHECK_FAILED = 1
EXIT_USAGE = 2

app = typer.Typer(name="organon", no_args_is_help=True, add_completion=False)
plugin_app = typer.Typer(name="plugin", no_args_is_help=True, help="Plugin kit: new, check, pack")
app.add_typer(plugin_app)
corpus_app = typer.Typer(name="corpus", no_args_is_help=True, help="Corpus tools")
app.add_typer(corpus_app)


def _fail(errors: dict[str, list[dict[str, object]]]) -> None:
    typer.echo(json.dumps(errors))
    raise typer.Exit(code=1)


@app.command()
def serve(port: Annotated[int | None, typer.Option(help="Port on 127.0.0.1")] = None) -> None:
    settings = load_settings()
    if port is not None:
        settings = settings.model_copy(update={"port": port})
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port)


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
        result = invoke(spec, spec.input_model.model_validate_json(body), OpContext(settings, JobRunner(settings)))
    except ValidationError as error:
        _fail(pydantic_errors(error))
        return
    except OrganonError as error:
        _fail(domain_errors(error))
        return
    typer.echo(result.model_dump_json())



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
