import httpx
from fastapi import FastAPI, Request, Response

from organon.errors import LegacyUnavailable
from organon.settings import LOOPBACK_HOST

LEGACY_PREFIX = "/legacy"
LEGACY_TIMEOUT_SECONDS = 30
CONTENT_TYPE = "content-type"
UNAVAILABLE_MESSAGE = "The existing server does not answer."


def install_legacy_proxy(app: FastAPI, legacy_port: int | None) -> None:
    if legacy_port is None:
        return
    base = f"http://{LOOPBACK_HOST}:{legacy_port}"

    async def forward(path: str, request: Request) -> Response:
        headers = {CONTENT_TYPE: request.headers[CONTENT_TYPE]} if CONTENT_TYPE in request.headers else {}
        try:
            async with httpx.AsyncClient(timeout=LEGACY_TIMEOUT_SECONDS) as client:
                upstream = await client.request(
                    request.method,
                    f"{base}/{path}",
                    params=request.query_params,
                    content=await request.body(),
                    headers=headers,
                )
        except httpx.HTTPError as error:
            raise LegacyUnavailable(UNAVAILABLE_MESSAGE) from error
        return Response(
            upstream.content,
            status_code=upstream.status_code,
            media_type=upstream.headers.get(CONTENT_TYPE),
        )

    app.add_api_route(f"{LEGACY_PREFIX}/{{path:path}}", forward, methods=["GET", "POST"], include_in_schema=False)
