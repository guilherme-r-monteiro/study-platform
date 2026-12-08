from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from organon.kit.checks import audio, checks, frame, grade, ingestor, package, runner_group, schemas, worker
from organon.kit.manifest import Manifest, ManifestUnreadable, PluginKind, load_manifest
from organon.kit.report import CheckResult, Report, check_result, make_report

GroupRun = Callable[[Manifest], list[CheckResult]]
BROWSER_KINDS = frozenset({PluginKind.ITEM_TYPE, PluginKind.TOOL, PluginKind.RENDERER, PluginKind.CODE_RUNNER})


@dataclass(frozen=True)
class CheckGroupSpec:
    run: GroupRun
    applies: Callable[[Manifest], bool]


def _kinds(*kinds: PluginKind) -> Callable[[Manifest], bool]:
    return lambda manifest: manifest.kind in kinds


def _has_frame(manifest: Manifest) -> bool:
    return manifest.kind in BROWSER_KINDS and bool(manifest.text("frame"))


def _has_worker(manifest: Manifest) -> bool:
    return manifest.worker is not None


def _always(manifest: Manifest) -> bool:
    return True


GROUPS: tuple[CheckGroupSpec, ...] = (
    CheckGroupSpec(package.run, _always),
    CheckGroupSpec(schemas.run, _kinds(PluginKind.ITEM_TYPE, PluginKind.TOOL)),
    CheckGroupSpec(grade.run, _kinds(PluginKind.ITEM_TYPE)),
    CheckGroupSpec(checks.run, _kinds(PluginKind.TOOL)),
    CheckGroupSpec(frame.run, _has_frame),
    CheckGroupSpec(runner_group.run, _kinds(PluginKind.CODE_RUNNER)),
    CheckGroupSpec(ingestor.run, _kinds(PluginKind.INGESTOR)),
    CheckGroupSpec(audio.run, _kinds(PluginKind.AUDIO_GRADER)),
    CheckGroupSpec(worker.run, _has_worker),
)


def run_checks(folder: Path) -> Report:
    try:
        manifest = load_manifest(folder)
    except ManifestUnreadable as error:
        return make_report("", "", "", "", [check_result("package.manifest_valid", [str(error)])])
    results = [result for group in GROUPS if group.applies(manifest) for result in group.run(manifest)]
    return make_report(manifest.text("id"), manifest.text("version"), manifest.text("kind"), manifest.text("contract"), results)
