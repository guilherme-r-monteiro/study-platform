from collections.abc import Collection
from pathlib import Path

from pydantic import JsonValue

from organon.errors import ErrorCode

STEPS_TYPE = "steps@1"
PARSONS_TYPE = "parsons@1"
IMAGE_TYPE = "image-regions@1"
DRILL_TYPE = "timed-drill@1"
KIND_RECIPES = {"text": {"text", "exact"}, "number": {"numeric"}, "choice": {"choice"}}
NUMERIC_RECIPE = "numeric"
NUMERIC_TYPE = "numeric@1"
Problem = tuple[str, ErrorCode, str]
Json = dict[str, JsonValue]


def structured_problems(
    type_name: str, body: Json, answer: Json, enabled_types: Collection[str], files_root: Path | None
) -> list[Problem]:
    if type_name == STEPS_TYPE:
        return _steps_problems(body, answer, enabled_types)
    if type_name == PARSONS_TYPE:
        return _parsons_problems(body, answer)
    if type_name == IMAGE_TYPE:
        return _image_problems(body, answer, files_root)
    if type_name == DRILL_TYPE:
        return _drill_problems(body, answer)
    return []


def _objects(value: JsonValue) -> list[Json]:
    return [entry for entry in value if isinstance(entry, dict)] if isinstance(value, list) else []


def _ids(entries: list[Json], key: str) -> set[JsonValue]:
    return {entry.get(key) for entry in entries}


def _steps_problems(body: Json, answer: Json, enabled_types: Collection[str]) -> list[Problem]:
    kinds = {step.get("step_id"): step.get("input_kind") for step in _objects(body.get("steps"))}
    problems: list[Problem] = []
    for index, step in enumerate(_objects(answer.get("steps"))):
        if step.get("step_id") not in kinds:
            problems.append((f"answer.steps[{index}].step_id", ErrorCode.SCHEMA_VIOLATION, "no step with this id in the body"))
        elif step.get("recipe") not in KIND_RECIPES.get(kinds[step.get("step_id")], set()):
            problems.append((f"answer.steps[{index}].recipe", ErrorCode.SCHEMA_VIOLATION, "the recipe does not fit the input kind of the step"))
        if step.get("recipe") == NUMERIC_RECIPE and NUMERIC_TYPE not in enabled_types:
            problems.append((f"answer.steps[{index}].recipe", ErrorCode.SCHEMA_VIOLATION, "the numeric recipe needs the numeric item type"))
    return problems


def _parsons_problems(body: Json, answer: Json) -> list[Problem]:
    known = _ids(_objects(body.get("lines")), "line_id")
    problems = [
        (f"answer.order[{index}].line_id", ErrorCode.SCHEMA_VIOLATION, "no line with this id in the body")
        for index, line in enumerate(_objects(answer.get("order")))
        if line.get("line_id") not in known
    ]
    distractors = answer.get("distractors")
    unknown = [
        (f"answer.distractors[{index}]", ErrorCode.SCHEMA_VIOLATION, "no line with this id in the body")
        for index, line_id in enumerate(distractors if isinstance(distractors, list) else [])
        if line_id not in known
    ]
    return problems + unknown


def _image_problems(body: Json, answer: Json, files_root: Path | None) -> list[Problem]:
    problems: list[Problem] = []
    image = body.get("image")
    file = image.get("file") if isinstance(image, dict) else None
    if files_root is not None and isinstance(file, str) and not _file_exists(files_root, file):
        problems.append(("body.image.file", ErrorCode.SCHEMA_VIOLATION, f"no file {file} in the subject files"))
    labels = body.get("labels")
    known = set(labels) if isinstance(labels, list) else set()
    for index, region in enumerate(_objects(answer.get("regions"))):
        if region.get("label") not in known:
            problems.append((f"answer.regions[{index}].label", ErrorCode.SCHEMA_VIOLATION, "no label with this name in the body"))
    return problems


def _file_exists(files_root: Path, file: str) -> bool:
    root = files_root.resolve()
    target = (root / file).resolve()
    return target.is_relative_to(root) and target.is_file()


def _drill_problems(body: Json, answer: Json) -> list[Problem]:
    stimuli = _ids(_objects(body.get("stimuli")), "stimulus_id")
    categories = body.get("categories")
    known = categories if isinstance(categories, list) else []
    labels = answer.get("labels")
    problems: list[Problem] = []
    for stimulus_id, category in (labels if isinstance(labels, dict) else {}).items():
        if stimulus_id not in stimuli:
            problems.append((f"answer.labels.{stimulus_id}", ErrorCode.SCHEMA_VIOLATION, "no stimulus with this id in the body"))
        elif category not in known:
            problems.append((f"answer.labels.{stimulus_id}", ErrorCode.SCHEMA_VIOLATION, "no category with this name in the body"))
    return problems
