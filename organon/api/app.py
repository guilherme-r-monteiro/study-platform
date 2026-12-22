from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import organon.ops  # noqa: F401
from organon.api.media import install_media_route
from organon.api.frame_policy import install_frame_policy
from organon.api.origin_guard import install_origin_guard
from organon.api.plugin_files import install_plugin_file_route
from organon.api.error_shape import install_error_handlers
from organon.api.network_guard import (
    PRIVATE_NETWORK_WRITE_MESSAGE,
    came_through_private_network,
    is_agent_write,
)
from organon.legacy.proxy import install_legacy_proxy
from organon.legacy.register import register_from_environment
from organon.api.uploads import install_upload_routes
from organon.api.registry import OperationSpec, OpContext, invoke, visible_operations
from organon.corpus.index import INDEX_JOB, index_job, ingest_then_index
from organon.corpus.intake import ADD_SOURCE_JOB, add_source_job
from organon.corpus.pipeline import INGEST_JOB, ingest_job
from organon.engine.prebuild import PREBUILD_JOB, PrebuildTimer, prebuild_job
from organon.errors import ErrorCode, Forbidden, NotFound
from organon.jobs.param_jobs import FIT_PARAMS_JOB, ParamFitTimer, fit_params_job
from organon.jobs.runner import JobRunner
from organon.speech.recall_jobs import TRANSCRIBE_RECALL_JOB, transcribe_recall_job
from organon.plugins.builtin import register_builtins
from organon.plugins.index_file import REPOSITORY_ROOT, PluginIndex
from organon.plugins.workers import close_pool
from organon.ops.testing import install_test_harness
from organon.plugins.files import TestPluginFolders
from organon.settings import Settings
from organon.speech.jobs import SPEECH_JOB, speech_job

API_PREFIX = "/api/v1"
STATIC_DIR = Path(__file__).resolve().parent.parent / "web" / "static"
ALL_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]
GZIP_MINIMUM_BYTES = 500


class Health(BaseModel):
    status: str
    legacy: bool


def _endpoint(spec: OperationSpec, context: OpContext) -> Callable[..., BaseModel]:
    def endpoint(body: spec.input_model, request: Request) -> BaseModel:  # type: ignore[name-defined]
        return invoke(spec, body, context, request.headers)

    endpoint.__name__ = spec.name.replace("/", "_")
    return endpoint


def _private_network_guard(spec: OperationSpec) -> Callable[[Request], None]:
    def guard(request: Request) -> None:
        if is_agent_write(spec) and came_through_private_network(request.headers):
            raise Forbidden(code=ErrorCode.PRIVATE_NETWORK_WRITE, message=PRIVATE_NETWORK_WRITE_MESSAGE)

    return guard


def _unknown_route(rest: str) -> None:
    raise NotFound(code=ErrorCode.UNKNOWN_OPERATION, message=f"no route {API_PREFIX}/{rest}")


def job_runner(settings: Settings) -> JobRunner:
    runner = JobRunner(settings)
    runner.register(ADD_SOURCE_JOB, partial(ingest_then_index, runner, partial(add_source_job, settings)))
    runner.register(INGEST_JOB, partial(ingest_then_index, runner, partial(ingest_job, settings)))
    runner.register(PREBUILD_JOB, partial(prebuild_job, settings, runner))
    runner.register(SPEECH_JOB, partial(speech_job, settings))
    runner.register(INDEX_JOB, partial(index_job, settings))
    runner.register(FIT_PARAMS_JOB, fit_params_job)
    runner.register(TRANSCRIBE_RECALL_JOB, partial(transcribe_recall_job, settings))
    return runner


def create_app(settings: Settings) -> FastAPI:
    runner = job_runner(settings)
    prebuild_timer = PrebuildTimer(settings, runner)
    param_fit_timer = ParamFitTimer(settings, runner)
    context = OpContext(settings=settings, runner=runner)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        register_from_environment(settings.home)
        register_builtins(PluginIndex(settings.home), REPOSITORY_ROOT)
        runner.start()
        prebuild_timer.start()
        param_fit_timer.start()
        try:
            yield
        finally:
            param_fit_timer.stop()
            prebuild_timer.stop()
            runner.stop()
            close_pool(settings.home)

    app = FastAPI(
        title="Organon",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.context = context
    app.add_middleware(GZipMiddleware, minimum_size=GZIP_MINIMUM_BYTES)
    install_error_handlers(app)
    install_origin_guard(app, API_PREFIX)
    install_frame_policy(app)
    legacy = settings.legacy_port is not None
    app.add_api_route(
        f"{API_PREFIX}/health", lambda: Health(status="ok", legacy=legacy), methods=["GET"], response_model=Health
    )
    for spec in visible_operations(settings.test_mode):
        app.add_api_route(
            f"{API_PREFIX}/{spec.name}",
            _endpoint(spec, context),
            methods=["POST"],
            dependencies=[Depends(_private_network_guard(spec))],
            response_model=spec.output_model,
            operation_id=spec.name,
            include_in_schema=not spec.test,
        )
    install_legacy_proxy(app, settings.legacy_port)
    install_media_route(app, settings)
    install_upload_routes(app, context)
    test_folders = TestPluginFolders()
    install_plugin_file_route(app, settings, test_folders)
    if settings.test_mode:
        install_test_harness(app, test_folders)
    app.add_api_route(f"{API_PREFIX}/{{rest:path}}", _unknown_route, methods=ALL_METHODS, include_in_schema=False)
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="web")
    return app
