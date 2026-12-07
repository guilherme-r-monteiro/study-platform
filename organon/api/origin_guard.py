from collections.abc import Awaitable, Callable, Mapping

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from organon.api.error_shape import domain_errors
from organon.errors import ErrorCode, Forbidden

NULL_ORIGIN = "null"
ORIGIN_NOT_ALLOWED_MESSAGE = "A request from a page without an origin, such as a plugin frame, cannot call the API."

NextCall = Callable[[Request], Awaitable[Response]]


def has_null_origin(headers: Mapping[str, str]) -> bool:
    return headers.get("origin", "").strip().lower() == NULL_ORIGIN


def install_origin_guard(app: FastAPI, api_prefix: str) -> None:
    refusal = Forbidden(ErrorCode.ORIGIN_NOT_ALLOWED, ORIGIN_NOT_ALLOWED_MESSAGE)

    async def origin_guard(request: Request, call_next: NextCall) -> Response:
        if request.url.path.startswith(f"{api_prefix}/") and has_null_origin(request.headers):
            return JSONResponse(domain_errors(refusal), status_code=refusal.status)
        return await call_next(request)

    app.middleware("http")(origin_guard)
