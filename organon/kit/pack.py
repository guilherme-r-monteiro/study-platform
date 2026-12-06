import hashlib
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

from organon.kit import REPORT_FILE_NAME
from organon.kit.manifest import load_manifest

FIXED_TIME = (1980, 1, 1, 0, 0, 0)
FILE_MODE = 0o644 << 16
EXCLUDED_DIRS = frozenset({"__pycache__"})
HASH_PREFIX_LENGTH = 12


@dataclass(frozen=True)
class PackResult:
    archive: Path
    sha256: str


def archive_names(folder: Path) -> list[str]:
    files = (path for path in folder.rglob("*") if path.is_file())
    names = (path.relative_to(folder).as_posix() for path in files if not EXCLUDED_DIRS & set(path.relative_to(folder).parts))
    return sorted(name for name in names if name != REPORT_FILE_NAME)


def archive_bytes(folder: Path) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in archive_names(folder):
            entry = zipfile.ZipInfo(name, FIXED_TIME)
            entry.external_attr = FILE_MODE
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, (folder / name).read_bytes())
    return buffer.getvalue()


def pack_plugin(folder: Path, out_dir: Path) -> PackResult:
    manifest = load_manifest(folder)
    content = archive_bytes(folder)
    digest = hashlib.sha256(content).hexdigest()
    out_dir.mkdir(parents=True, exist_ok=True)
    archive = out_dir / f"{manifest.text('id')}-{manifest.text('version')}-{digest[:HASH_PREFIX_LENGTH]}.zip"
    archive.write_bytes(content)
    return PackResult(archive=archive, sha256=digest)
