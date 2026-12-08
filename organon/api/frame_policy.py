from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

from organon.plugins.files import CSP_HEADER, HOST_PAGE_POLICY

NextCall = Callable[[Request], Awaitable[Response]]


def install_frame_policy(app: FastAPI) -> None:
    async def frame_policy(request: Request, call_next: NextCall) -> Response:
        response = await call_next(request)
        if CSP_HEADER not in response.headers:
            response.headers[CSP_HEADER] = HOST_PAGE_POLICY
        return response

    app.middleware("http")(frame_policy)
