import threading
from enum import StrEnum
from pathlib import Path

from pydantic import AwareDatetime, BaseModel, ConfigDict

from organon.kit.manifest import PluginKind
from organon.kit.report import CheckResult
from organon.store.registry_file import write_atomically

PLUGINS_FOLDER = "plugins"
INDEX_NAME = "index.json"
BUILTIN_FOLDER = Path(PLUGINS_FOLDER) / "builtin"
REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
INDEX_LOCK = threading.RLock()


class PluginState(StrEnum):
    CONFIRMED = "confirmed"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    REJECTED = "rejected"


class PluginOrigin(StrEnum):
    BUILTIN = "builtin"
    INSTALLED = "installed"


class InstallReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    checks: list[CheckResult]


class IndexEntry(BaseModel):
    model_config = ConfigDict(frozen=True)

    plugin_id: str
    version: str
    kind: PluginKind
    contract: str
    origin: PluginOrigin
    state: PluginState
    server_parts: list[str]
    license: str
    content_sha256: str
    installed_at: AwareDatetime
    confirmed_at: AwareDatetime | None = None
    report: InstallReport | None = None

    @property
    def major(self) -> int:
        return int(self.version.split(".", 1)[0])


class IndexDocument(BaseModel):
    plugins: list[IndexEntry] = []


def version_key(version: str) -> tuple[tuple[int, ...], bool, list[tuple[bool, int, str]]]:
    core, _, prerelease = version.split("+", 1)[0].partition("-")
    identifiers = [(not part.isdigit(), int(part) if part.isdigit() else 0, part) for part in prerelease.split(".") if part]
    return tuple(int(number) for number in core.split(".")), not identifiers, identifiers


class PluginIndex:
    def __init__(self, home: Path) -> None:
        self.home = home
        self.root = home / PLUGINS_FOLDER
        self.path = self.root / INDEX_NAME

    def entries(self) -> list[IndexEntry]:
        if not self.path.exists():
            return []
        return IndexDocument.model_validate_json(self.path.read_text(encoding="utf-8")).plugins

    def find(self, plugin_id: str, version: str) -> IndexEntry | None:
        return next((e for e in self.entries() if (e.plugin_id, e.version) == (plugin_id, version)), None)

    def versions(self, plugin_id: str, major: int | None = None) -> list[IndexEntry]:
        matching = [
            entry
            for entry in self.entries()
            if entry.plugin_id == plugin_id and entry.state != PluginState.REJECTED and major in (None, entry.major)
        ]
        return sorted(matching, key=lambda entry: version_key(entry.version))

    def folder(self, entry: IndexEntry) -> Path:
        if entry.origin == PluginOrigin.BUILTIN:
            return REPOSITORY_ROOT / BUILTIN_FOLDER / entry.plugin_id
        return self.root / entry.plugin_id / entry.version

    def put(self, entry: IndexEntry) -> None:
        with INDEX_LOCK:
            key = (entry.plugin_id, entry.version)
            others = [e for e in self.entries() if (e.plugin_id, e.version) != key]
            self.replace_all([*others, entry])

    def replace_all(self, entries: list[IndexEntry]) -> None:
        write_atomically(self.path, IndexDocument(plugins=entries).model_dump_json(indent=2))
