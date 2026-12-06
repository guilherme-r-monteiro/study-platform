from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import organon.ops  # noqa: F401
from organon.api.error_shape import install_error_handlers
from organon.api.registry import OperationSpec, OpContext, invoke, visible_operations
from organon.errors import ErrorCode, NotFound
from organon.jobs.runner import JobRunner
from organon.settings import Settings

API_PREFIX = "/api/v1"
STATIC_DIR = Path(__file__).resolve().parent.parent / "web" / "static"
ALL_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]


class Health(BaseModel):
    status: str


def _endpoint(spec: OperationSpec, context: OpContext) -> Callable[..., BaseModel]:
    def endpoint(body: spec.input_model) -> BaseModel:  # type: ignore[name-defined]
        return invoke(spec, body, context)

    endpoint.__name__ = spec.name.replace("/", "_")
    return endpoint


def _unknown_route(rest: str) -> None:
    raise NotFound(code=ErrorCode.UNKNOWN_OPERATION, message=f"no route {API_PREFIX}/{rest}")


def _health() -> Health:
    return Health(status="ok")


def create_app(settings: Settings) -> FastAPI:
    runner = JobRunner(settings)
    context = OpContext(settings=settings, runner=runner)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        runner.start()
        try:
            yield
        finally:
            runner.stop()

    app = FastAPI(
        title="Organon",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.context = context
    install_error_handlers(app)
    app.add_api_route(f"{API_PREFIX}/health", _health, methods=["GET"], response_model=Health)
    for spec in visible_operations(settings.test_mode):
        app.add_api_route(
            f"{API_PREFIX}/{spec.name}",
            _endpoint(spec, context),
            methods=["POST"],
            response_model=spec.output_model,
            operation_id=spec.name,
            include_in_schema=not spec.test,
        )
    app.add_api_route(f"{API_PREFIX}/{{rest:path}}", _unknown_route, methods=ALL_METHODS, include_in_schema=False)
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="web")
    return app
