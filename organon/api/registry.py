import inspect
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Literal, get_type_hints

from pydantic import BaseModel

from organon.api.network_guard import came_from_server_page
from organon.errors import ErrorCode, Forbidden
from organon.jobs.runner import JobRunner
from organon.settings import Settings

Client = Literal["agent", "web"]
TEST_PREFIX = "_test/"
NO_HEADERS: Mapping[str, str] = MappingProxyType({})


@dataclass(frozen=True)
class OpContext:
    settings: Settings
    runner: JobRunner


@dataclass(frozen=True)
class OperationSpec:
    name: str
    who: frozenset[Client]
    writes: bool
    handler: Callable[..., BaseModel]
    input_model: type[BaseModel]
    output_model: type[BaseModel]
    test: bool
    takes_context: bool
    web_confirmation: bool = False


OPERATIONS: dict[str, OperationSpec] = {}

Handler = Callable[..., Any]


def _register(name: str, who: set[Client], writes: bool, test: bool, web_confirmation: bool = False) -> Callable[[Handler], Handler]:
    def decorate(handler: Handler) -> Handler:
        hints = get_type_hints(handler)
        parameters = list(inspect.signature(handler).parameters)
        OPERATIONS[name] = OperationSpec(
            name=name,
            who=frozenset(who),
            writes=writes,
            handler=handler,
            input_model=hints[parameters[0]],
            output_model=hints["return"],
            test=test,
            takes_context=len(parameters) > 1,
            web_confirmation=web_confirmation,
        )
        return handler

    return decorate


def operation(name: str, *, who: set[Client], writes: bool, web_confirmation: bool = False) -> Callable[[Handler], Handler]:
    return _register(name, who, writes, test=False, web_confirmation=web_confirmation)


def test_operation(name: str) -> Callable[[Handler], Handler]:
    return _register(TEST_PREFIX + name, {"agent", "web"}, writes=True, test=True)


def visible_operations(test_mode: bool) -> list[OperationSpec]:
    return [spec for spec in OPERATIONS.values() if test_mode or not spec.test]


def invoke(spec: OperationSpec, body: BaseModel, context: OpContext, headers: Mapping[str, str] = NO_HEADERS) -> BaseModel:
    if spec.web_confirmation and not came_from_server_page(headers, context.settings.port):
        raise Forbidden(ErrorCode.CONFIRMATION_REQUIRED_FROM_WEB, "Confirm in the web interface on the computer.")
    if spec.takes_context:
        return spec.handler(body, context)
    return spec.handler(body)
