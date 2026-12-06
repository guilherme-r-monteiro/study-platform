import json
from pathlib import Path

from organon.kit.manifest import PluginKind
from organon.kit.new import new_plugin
from organon.kit.report import CheckStatus, Report


def copy_template(kind: str, dest: Path) -> Path:
    return new_plugin(PluginKind(kind), f"t-{kind}", dest)


def read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


def status_of(report: Report, check_id: str) -> CheckStatus:
    return next(check.status for check in report.checks if check.id == check_id)


def failed_ids(report: Report) -> list[str]:
    return [check.id for check in report.checks if check.status == CheckStatus.FAILED]
