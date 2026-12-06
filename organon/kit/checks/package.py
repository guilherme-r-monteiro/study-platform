from organon.kit import CONTRACTS_DIR
from organon.kit.files import contract_validator, inside_folder, read_object, schema_problems
from organon.kit.manifest import Manifest, supported_contract
from organon.kit.report import CheckResult, check_result

MANIFEST_SCHEMA = "manifest.schema.json"
SPDX_FILE = CONTRACTS_DIR / "spdx-ids.json"
NAMED_FILE_FIELDS = ("frame", "worker", "fixtures")


def manifest_valid(manifest: Manifest) -> CheckResult:
    return check_result("package.manifest_valid", schema_problems(contract_validator(MANIFEST_SCHEMA), manifest.data, "plugin.json"))


def contract_supported(manifest: Manifest) -> CheckResult:
    kind = manifest.kind
    if kind is None:
        return check_result("package.contract_supported", [f"unknown kind {manifest.text('kind')!r}"])
    expected = supported_contract(kind)
    problems = [] if manifest.text("contract") == expected else [f"contract {manifest.text('contract')!r} is not {expected!r}"]
    return check_result("package.contract_supported", problems)


def files_exist(manifest: Manifest) -> CheckResult:
    named = {field: manifest.text(field) for field in NAMED_FILE_FIELDS if manifest.text(field)}
    named |= {f"schemas.{name}": path for name, path in manifest.schemas.items()}
    return check_result("package.files_exist", [problem for field, path in named.items() for problem in _path_problems(manifest, field, path)])


def license_spdx(manifest: Manifest) -> CheckResult:
    ids = read_object(SPDX_FILE)["ids"]
    license_id = manifest.text("license")
    problems = [] if isinstance(ids, list) and license_id in ids else [f"license {license_id!r} is not an SPDX license id"]
    return check_result("package.license_spdx", problems)


def run(manifest: Manifest) -> list[CheckResult]:
    return [manifest_valid(manifest), contract_supported(manifest), files_exist(manifest), license_spdx(manifest)]


def _path_problems(manifest: Manifest, field: str, path: str) -> list[str]:
    target = inside_folder(manifest.folder, path)
    if target is None:
        return [f"{field} {path!r} leaves the plugin folder"]
    if not target.exists():
        return [f"{field} {path!r} does not exist"]
    return []
