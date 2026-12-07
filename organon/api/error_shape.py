from collections.abc import Sequence
from dataclasses import asdict

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from organon.errors import STATUS_INVALID, OrganonError

BODY_PREFIX = "body"


def field_path(location: Sequence[str | int]) -> str:
    parts = list(location[1:]) if location and location[0] == BODY_PREFIX else list(location)
    path = ""
    for part in parts:
        if isinstance(part, int):
            path += f"[{part}]"
        else:
            path += f".{part}" if path else str(part)
    return path


def validation_errors(errors: Sequence[dict[str, object]]) -> dict[str, list[dict[str, object]]]:
    return {
        "errors": [
            {"field": field_path(tuple(error["loc"])), "code": error["type"], "message": error["msg"]}  # type: ignore[arg-type]
            for error in errors
        ]
    }


def domain_errors(error: OrganonError) -> dict[str, list[dict[str, object]]]:
    return {"errors": [asdict(entry) for entry in error.entries()]}


def pydantic_errors(error: ValidationError) -> dict[str, list[dict[str, object]]]:
    return validation_errors(error.errors(include_url=False))  # type: ignore[arg-type]


async def _on_validation(request: Request, error: RequestValidationError) -> JSONResponse:
    return JSONResponse(validation_errors(error.errors()), status_code=STATUS_INVALID)


async def _on_domain(request: Request, error: OrganonError) -> JSONResponse:
    return JSONResponse(domain_errors(error), status_code=error.status)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, _on_validation)  # type: ignore[arg-type]
    app.add_exception_handler(OrganonError, _on_domain)  # type: ignore[arg-type]
