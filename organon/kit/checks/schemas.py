from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from pydantic import JsonValue

from organon.kit.files import FixtureUnreadable, fixture_files, inside_folder, read_json, read_object, schema_problems
from organon.kit.manifest import Manifest, PluginKind
from organon.kit.report import CheckResult, check_result

STATE_SCHEMA = "state"
FIXTURE_FIELDS: dict[PluginKind, list[tuple[str, str, str | None]]] = {
    PluginKind.ITEM_TYPE: [
        ("bodies/*.json", "body", None),
        ("grade/*.json", "body", "body"),
        ("grade/*.json", "answer", "answer"),
        ("grade/*.json", "input", "input"),
    ],
    PluginKind.TOOL: [
        ("states/*.json", "state", None),
        ("checks/*.json", "state", "state"),
    ],
}


def valid_2020_12(manifest: Manifest) -> CheckResult:
    problems = [problem for name, path in manifest.schemas.items() for problem in _schema_problems(manifest.folder, name, path)]
    return check_result("schemas.valid_2020_12", problems)


def fixtures_valid(manifest: Manifest) -> CheckResult:
    validators, problems = _validators(manifest)
    fixtures_dir = manifest.folder / manifest.text("fixtures")
    for pattern, schema_name, field in FIXTURE_FIELDS.get(manifest.kind, []) if manifest.kind else []:
        files = fixture_files(fixtures_dir, pattern)
        if not files:
            problems.append(f"no fixture matches {pattern}")
        problems += [problem for path in files for problem in _fixture_problems(path, validators.get(schema_name), schema_name, field)]
    return check_result("schemas.fixtures_valid", problems)


def run(manifest: Manifest) -> list[CheckResult]:
    return [valid_2020_12(manifest), fixtures_valid(manifest)]


def _load_schema(folder: Path, path: str) -> dict[str, JsonValue]:
    target = inside_folder(folder, path)
    if target is None:
        raise FixtureUnreadable(f"{path} leaves the plugin folder")
    return read_object(target)


def _schema_problems(folder: Path, name: str, path: str) -> list[str]:
    try:
        Draft202012Validator.check_schema(_load_schema(folder, path))
    except FixtureUnreadable as error:
        return [f"schema {name}: {error}"]
    except SchemaError as error:
        return [f"schema {name}: {error.message}"]
    return []


def _validators(manifest: Manifest) -> tuple[dict[str, Draft202012Validator], list[str]]:
    validators: dict[str, Draft202012Validator] = {}
    problems: list[str] = []
    for name, path in manifest.schemas.items():
        try:
            schema = _load_schema(manifest.folder, path)
            Draft202012Validator.check_schema(schema)
            validators[name] = Draft202012Validator(schema)
        except (FixtureUnreadable, SchemaError):
            problems.append(f"schema {name} is not usable")
    return validators, problems


def _fixture_problems(path: Path, validator: Draft202012Validator | None, schema_name: str, field: str | None) -> list[str]:
    if validator is None:
        return []
    label = f"{path.parent.name}/{path.name}"
    try:
        data = read_json(path)
    except FixtureUnreadable as error:
        return [str(error)]
    if field is None:
        return schema_problems(validator, data, f"{label} {schema_name}")
    if not isinstance(data, dict) or field not in data:
        return [f"{label}: no field {field}"]
    if isinstance(data[field], str) and schema_name == STATE_SCHEMA:
        return []
    return schema_problems(validator, data[field], f"{label} {schema_name}")
