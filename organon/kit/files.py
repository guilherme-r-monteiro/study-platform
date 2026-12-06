import json
from functools import cache
from pathlib import Path

from jsonschema import Draft202012Validator
from pydantic import JsonValue

from organon.kit import CONTRACTS_DIR


class FixtureUnreadable(Exception):
    pass


def read_json(path: Path) -> JsonValue:
    try:
        data: JsonValue = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise FixtureUnreadable(f"{path.name}: {error}") from error
    return data


def read_object(path: Path) -> dict[str, JsonValue]:
    data = read_json(path)
    if not isinstance(data, dict):
        raise FixtureUnreadable(f"{path.name}: not a JSON object")
    return data


@cache
def contract_validator(file_name: str) -> Draft202012Validator:
    return Draft202012Validator(json.loads((CONTRACTS_DIR / file_name).read_text(encoding="utf-8")))


def schema_problems(validator: Draft202012Validator, data: JsonValue, label: str) -> list[str]:
    return [f"{label} /{'/'.join(str(part) for part in error.absolute_path)}: {error.message}" for error in validator.iter_errors(data)]


def inside_folder(folder: Path, relative: str) -> Path | None:
    root = folder.resolve()
    target = (folder / relative).resolve()
    return target if target.is_relative_to(root) else None


def fixture_files(folder: Path, pattern: str) -> list[Path]:
    return sorted(path for path in folder.glob(pattern) if path.is_file())

