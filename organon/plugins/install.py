import hashlib
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath

from organon import clock
from organon.errors import Conflict, ErrorCode, Invalid, PluginCheckFailed
from organon.kit import MANIFEST_FILE_NAME
from organon.kit.checks import package
from organon.kit.manifest import Manifest, ManifestUnreadable, load_manifest
from organon.kit.pack import archive_names
from organon.kit.report import CheckResult, CheckStatus, Report, check_result, make_report
from organon.kit.runner import run_checks
from organon.plugins.index_file import (
    INDEX_LOCK,
    IndexEntry,
    InstallReport,
    PluginIndex,
    PluginOrigin,
    PluginState,
)
from organon.settings import load_settings

SOURCE_FIELD = "source_path"
STAGING_PREFIX = ".staging-"
FILES_CHECK = "package.files_exist"


def _refused(message: str) -> Invalid:
    return Invalid(ErrorCode.SCHEMA_VIOLATION, message, SOURCE_FIELD)


def _safe_entry(info: zipfile.ZipInfo) -> bool:
    name = info.filename
    parts = PurePosixPath(name).parts
    absolute = name.startswith("/") or bool(PureWindowsPath(name).drive)
    return not (absolute or ".." in parts or "\\" in name or stat.S_ISLNK(info.external_attr >> 16))


def _extract(archive: Path, target: Path) -> None:
    try:
        with zipfile.ZipFile(archive) as bundle:
            unsafe = [info.filename for info in bundle.infolist() if not _safe_entry(info)]
            if unsafe:
                raise _refused(f"the archive has unsafe entries: {', '.join(unsafe)}")
            bundle.extractall(target)
    except (zipfile.BadZipFile, OSError) as error:
        raise _refused(f"not a readable plugin archive: {error}") from error


def _copy_folder(source: Path, target: Path) -> None:
    links = [path.name for path in source.rglob("*") if path.is_symlink()]
    if links:
        raise _refused(f"the folder has links: {', '.join(links)}")
    for name in archive_names(source):
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target / name)


def _stage(source: Path, target: Path) -> None:
    target.mkdir()
    if source.is_file():
        _extract(source, target)
    elif (source / MANIFEST_FILE_NAME).is_file():
        _copy_folder(source, target)


def content_sha256(folder: Path) -> str:
    lines = [f"{name}\0{hashlib.sha256((folder / name).read_bytes()).hexdigest()}" for name in archive_names(folder)]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def server_parts(folder: Path, manifest: Manifest) -> list[str]:
    if manifest.worker is None:
        return []
    worker_folder = PurePosixPath((folder / manifest.worker).resolve().relative_to(folder.resolve())).parent
    return [name for name in archive_names(folder) if PurePosixPath(name).is_relative_to(worker_folder)]


def _installed_entry(index: PluginIndex, folder: Path, digest: str) -> IndexEntry | None:
    try:
        manifest = load_manifest(folder)
    except ManifestUnreadable:
        return None
    entry = index.find(manifest.text("id"), manifest.text("version"))
    if entry is None or entry.state == PluginState.REJECTED:
        return None
    if entry.content_sha256 != digest:
        message = f"{entry.plugin_id} {entry.version} is installed with other content"
        raise Conflict(ErrorCode.VERSION_CONFLICT, message, SOURCE_FIELD)
    return entry


def _require_passed(report: Report) -> Report:
    if not report.passed:
        raise PluginCheckFailed([(check.id, check.message) for check in report.checks if check.status == CheckStatus.FAILED])
    return report


def full_report(folder: Path) -> Report:
    return _require_passed(run_checks(folder))


def _static_results(manifest: Manifest) -> list[CheckResult]:
    results = package.run(manifest)
    worker = manifest.worker
    if worker is None or not (PurePosixPath(worker).is_absolute() or PureWindowsPath(worker).anchor):
        return results
    refusal = check_result(FILES_CHECK, [f"worker {worker!r} is not a relative path"])
    return [refusal if result.id == FILES_CHECK else result for result in results]


def _install_report(folder: Path) -> Report:
    try:
        manifest = load_manifest(folder)
    except ManifestUnreadable:
        return full_report(folder)
    names = (manifest.text(name) for name in ("id", "version", "kind", "contract"))
    static = _require_passed(make_report(*names, _static_results(manifest)))
    return static if manifest.worker else full_report(folder)


def _new_entry(folder: Path, report: Report, digest: str) -> IndexEntry:
    manifest = load_manifest(folder)
    waits = manifest.worker is not None
    return IndexEntry(
        plugin_id=report.plugin_id,
        version=report.version,
        kind=report.kind,
        contract=report.contract,
        origin=PluginOrigin.INSTALLED,
        state=PluginState.AWAITING_CONFIRMATION if waits else PluginState.CONFIRMED,
        server_parts=server_parts(folder, manifest),
        license=manifest.text("license"),
        content_sha256=digest,
        installed_at=clock.now(),
        report=InstallReport(checks=report.checks),
    )


def _register_copy(index: PluginIndex, staged: Path) -> IndexEntry:
    digest = content_sha256(staged)
    existing = _installed_entry(index, staged, digest)
    if existing is not None:
        return existing
    entry = _new_entry(staged, _install_report(staged), digest)
    target = index.folder(entry)
    shutil.rmtree(target, ignore_errors=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    staged.rename(target)
    index.put(entry)
    return entry


def install(source_path: Path, home: Path | None = None) -> IndexEntry:
    if not (source_path.is_absolute() and source_path.exists()):
        raise Invalid(ErrorCode.FILE_NOT_FOUND, "source_path must be an absolute path of a folder or a zip", SOURCE_FIELD)
    index = PluginIndex(home or load_settings().home)
    index.root.mkdir(parents=True, exist_ok=True)
    with INDEX_LOCK, tempfile.TemporaryDirectory(dir=index.root, prefix=STAGING_PREFIX) as staging:
        staged = Path(staging) / "plugin"
        _stage(source_path, staged)
        return _register_copy(index, staged)
