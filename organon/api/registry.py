import inspect
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, get_type_hints

from pydantic import BaseModel

from organon.jobs.runner import JobRunner
from organon.settings import Settings

Client = Literal["agent", "web"]
TEST_PREFIX = "_test/"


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


OPERATIONS: dict[str, OperationSpec] = {}

Handler = Callable[..., Any]


def _register(name: str, who: set[Client], writes: bool, test: bool) -> Callable[[Handler], Handler]:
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
        )
        return handler

    return decorate


def operation(name: str, *, who: set[Client], writes: bool) -> Callable[[Handler], Handler]:
    return _register(name, who, writes, test=False)


def test_operation(name: str) -> Callable[[Handler], Handler]:
    return _register(TEST_PREFIX + name, {"agent", "web"}, writes=True, test=True)


def visible_operations(test_mode: bool) -> list[OperationSpec]:
    return [spec for spec in OPERATIONS.values() if test_mode or not spec.test]


def invoke(spec: OperationSpec, body: BaseModel, context: OpContext) -> BaseModel:
    if spec.takes_context:
        return spec.handler(body, context)
    return spec.handler(body)
