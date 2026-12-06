import json
from typing import Annotated

import typer
import uvicorn
from pydantic import ValidationError

from organon.api.app import create_app
from organon.api.error_shape import domain_errors, pydantic_errors
from organon.api.registry import OpContext, invoke, visible_operations
from organon.errors import ErrorCode, NotFound, OrganonError
from organon.jobs.runner import JobRunner
from organon.settings import load_settings

NOTHING_TO_DOWNLOAD = "nothing to download"

app = typer.Typer(name="organon", no_args_is_help=True, add_completion=False)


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
def setup() -> None:
    typer.echo(NOTHING_TO_DOWNLOAD)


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

