import json
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, JsonValue

from organon.kit import MANIFEST_FILE_NAME

CONTRACT_MAJOR = 1


class PluginKind(StrEnum):
    ITEM_TYPE = "item-type"
    TOOL = "tool"
    CODE_RUNNER = "code-runner"
    RENDERER = "renderer"
    INGESTOR = "ingestor"
    AUDIO_GRADER = "audio-grader"


class ManifestUnreadable(Exception):
    pass


class Manifest(BaseModel):
    model_config = ConfigDict(frozen=True)

    folder: Path
    data: dict[str, JsonValue]

    def text(self, field: str) -> str:
        value = self.data.get(field)
        return value if isinstance(value, str) else ""

    @property
    def kind(self) -> PluginKind | None:
        return PluginKind(self.text("kind")) if self.text("kind") in set(PluginKind) else None

    @property
    def schemas(self) -> dict[str, str]:
        value = self.data.get("schemas")
        if not isinstance(value, dict):
            return {}
        return {name: path for name, path in value.items() if isinstance(path, str)}

    @property
    def kind_fields(self) -> dict[str, JsonValue]:
        value = self.data.get("kind_fields")
        return value if isinstance(value, dict) else {}

    @property
    def worker(self) -> str | None:
        return self.text("worker") or None


def supported_contract(kind: PluginKind) -> str:
    return f"{kind.value}@{CONTRACT_MAJOR}"


def load_manifest(folder: Path) -> Manifest:
    path = folder / MANIFEST_FILE_NAME
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ManifestUnreadable(f"{MANIFEST_FILE_NAME} is not readable JSON: {error}") from error
    if not isinstance(data, dict):
        raise ManifestUnreadable(f"{MANIFEST_FILE_NAME} is not a JSON object")
    return Manifest(folder=folder, data=data)
