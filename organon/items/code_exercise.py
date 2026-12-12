from pydantic import BaseModel, ConfigDict, Field, JsonValue

CODE_EXERCISE_TYPE = "code-exercise@1"
TESTS_FIELD = "tests"
OUTPUT_KB = 16


class CodeTest(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    code: str
    hidden: bool = False


class CodeLimits(BaseModel):
    model_config = ConfigDict(frozen=True)

    time_ms: int
    memory_mb: int
    output_kb: int = Field(default=OUTPUT_KB)


class CodeAnswer(BaseModel):
    model_config = ConfigDict(frozen=True)

    tests: list[CodeTest]
    limits: CodeLimits


def visible_tests(tests: list[CodeTest]) -> list[CodeTest]:
    return [test for test in tests if not test.hidden]


def visible_answer(answer: dict[str, JsonValue]) -> dict[str, JsonValue]:
    parsed = CodeAnswer.model_validate(answer)
    return {TESTS_FIELD: [test.model_dump() for test in visible_tests(parsed.tests)]}


def public_answer(type_name: str, answer: dict[str, JsonValue]) -> dict[str, JsonValue]:
    return visible_answer(answer) if type_name == CODE_EXERCISE_TYPE else answer


def code_exercise_problems(body: dict[str, JsonValue], answer: dict[str, JsonValue]) -> list[tuple[str, str]]:
    problems: list[tuple[str, str]] = []
    files = body.get("starter_files")
    if isinstance(files, dict) and body.get("entry") not in files:
        problems.append(("body.entry", "entry must be a key of starter_files"))
    names = [test.get("name") for test in answer.get(TESTS_FIELD, []) if isinstance(test, dict)]
    if len(names) != len(set(names)):
        problems.append(("answer.tests", "test names must be unique"))
    return problems
