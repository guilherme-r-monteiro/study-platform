import hashlib
import importlib.util
import os
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import httpx
from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder
from pydantic import BaseModel, ConfigDict

from organon.corpus.embedding import EMBEDDING_MODEL, EMBEDDING_MODEL_VERSION, RERANKER_MODEL
from organon.errors import DownloadFailed, ErrorCode, OrganonError
from organon.speech.transcriber import WHISPER_MODEL_NAME

MODELS_FOLDER = "models"
TOPIC_MODEL_NAME = "paraphrase-multilingual-minilm-l12-v2"
FILE_URL = "https://huggingface.co/{repository}/resolve/{revision}/{name}"
RELEASE_URL = "https://github.com/{repository}/releases/download/{revision}/{name}"
KOKORO_MODEL_NAME = "kokoro"
KOKORO_MODEL_FILE = "kokoro-v1.0.onnx"
KOKORO_VOICES_FILE = "voices-v1.0.bin"
PARTIAL_SUFFIX = ".part"
CHUNK_BYTES = 1024 * 1024
DOWNLOAD_TIMEOUT_S = 60.0
DOCLING_MODEL_NAME = "docling"
DOCLING_MODULE = "docling.document_converter"
MANIFEST_NAME = "MANIFEST.sha256"


class ModelSpec(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    repository: str
    revision: str
    files: dict[str, str]
    url: str = FILE_URL


class ModelCheckFailed(OrganonError):
    def __init__(self, message: str) -> None:
        super().__init__(ErrorCode.MODEL_CHECK_FAILED, message)


MODELS: list[ModelSpec] = [
    ModelSpec(
        name=WHISPER_MODEL_NAME,
        repository="Systran/faster-whisper-small",
        revision="536b0662742c02347bc0e980a01041f333bce120",
        files={
            "config.json": "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828",
            "model.bin": "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
            "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
            "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
        },
    ),
    ModelSpec(
        name=TOPIC_MODEL_NAME,
        repository="qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q",
        revision="faf4aa4225822f3bc6376869cb1164e8e3feedd0",
        files={
            "config.json": "c8ec081fdad2df991bf5abbf18418fec7a5cdaa421f60ffb060a30040b8c376f",
            "model_optimized.onnx": "634d0f66c29dc934c8fa72b8a4fe91dd4d420a22f1d82a241058d4316e659a99",
            "ort_config.json": "99881c45e073696289224931dd48694398bc6bcd1fe7cb7018bca1e0cc00e1fc",
            "special_tokens_map.json": "8c785abebea9ae3257b61681b4e6fd8365ceafde980c21970d001e834cf10835",
            "tokenizer.json": "fa685fc160bbdbab64058d4fc91b60e62d207e8dc60b9af5c002c5ab946ded00",
            "tokenizer_config.json": "0666eebf692422757e1dddf3c9fb1ded73ba3dc726c5828671fc89e45bf3609f",
            "unigram.json": "da145b5e7700ae40f16691ec32a0b1fdc1ee3298db22a31ea55f57a966c4a65d",
        },
    ),
    ModelSpec(
        name=KOKORO_MODEL_NAME,
        repository="thewh1teagle/kokoro-onnx",
        revision="model-files-v1.0",
        url=RELEASE_URL,
        files={
            KOKORO_MODEL_FILE: "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
            KOKORO_VOICES_FILE: "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
        },
    ),
]


def models_dir(home: Path) -> Path:
    return home / MODELS_FOLDER


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _matches(path: Path, sha256: str) -> bool:
    return path.is_file() and _sha256(path) == sha256


def _fetch(url: str, target: Path) -> None:
    try:
        with httpx.stream("GET", url, follow_redirects=True, timeout=DOWNLOAD_TIMEOUT_S) as response:
            response.raise_for_status()
            with target.open("wb") as stream:
                for chunk in response.iter_bytes(CHUNK_BYTES):
                    stream.write(chunk)
    except httpx.HTTPError as error:
        raise DownloadFailed(f"{type(error).__name__}: {error} for {url}") from error


def _download(spec: ModelSpec, folder: Path, name: str) -> None:
    target = folder / name
    partial = folder / (name + PARTIAL_SUFFIX)
    url = spec.url.format(repository=spec.repository, revision=spec.revision, name=name)
    try:
        _fetch(url, partial)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)


def docling_installed() -> bool:
    try:
        return importlib.util.find_spec(DOCLING_MODULE) is not None
    except ModuleNotFoundError:
        return False


def _fetch_docling(folder: Path, force: bool) -> None:
    from docling.utils.model_downloader import download_models

    try:
        download_models(folder, force=force, with_picture_classifier=False, with_rapidocr=False)
    except OSError as error:
        raise DownloadFailed(f"{type(error).__name__}: {error} for the Docling models") from error


def _docling_hashes(folder: Path) -> dict[str, str]:
    files = (path for path in sorted(folder.rglob("*")) if path.is_file())
    names = (path.relative_to(folder) for path in files)
    return {
        name.as_posix(): _sha256(folder / name)
        for name in names
        if name.name != MANIFEST_NAME and not any(part.startswith(".") for part in name.parts)
    }


def verify_docling(home: Path) -> None:
    folder = models_dir(home) / DOCLING_MODEL_NAME
    manifest = folder / MANIFEST_NAME
    if not manifest.is_file():
        raise ModelCheckFailed(f"{DOCLING_MODEL_NAME}: {manifest} is missing")
    for line in manifest.read_text(encoding="utf-8").splitlines():
        sha256, name = line.split("  ", 1)
        if not _matches(folder / name, sha256):
            raise ModelCheckFailed(f"{DOCLING_MODEL_NAME}: {folder / name} is missing or its SHA-256 is wrong")


def download_docling(home: Path) -> None:
    folder = models_dir(home) / DOCLING_MODEL_NAME
    manifest = folder / MANIFEST_NAME
    first = not manifest.is_file()
    if not first:
        try:
            verify_docling(home)
            return
        except ModelCheckFailed:
            pass
    _fetch_docling(folder, force=not first)
    if first:
        lines = "".join(f"{sha256}  {name}\n" for name, sha256 in _docling_hashes(folder).items())
        manifest.write_text(lines, encoding="utf-8")


def _docling_names() -> list[str]:
    return [DOCLING_MODEL_NAME] if docling_installed() else []


def download_all(home: Path) -> list[str]:
    for spec in MODELS:
        folder = models_dir(home) / spec.name
        folder.mkdir(parents=True, exist_ok=True)
        for name, sha256 in spec.files.items():
            if not _matches(folder / name, sha256):
                _download(spec, folder, name)
    if docling_installed():
        download_docling(home)
    return [*(spec.name for spec in MODELS), *_docling_names()]


def verify_model(home: Path, spec: ModelSpec) -> None:
    folder = models_dir(home) / spec.name
    for name, sha256 in spec.files.items():
        if not _matches(folder / name, sha256):
            raise ModelCheckFailed(f"{spec.name}: {folder / name} is missing or its SHA-256 is wrong")


def verify_all(home: Path) -> list[str]:
    for spec in MODELS:
        verify_model(home, spec)
    if docling_installed():
        verify_docling(home)
    return [*(spec.name for spec in MODELS), *_docling_names()]


def find_model(name: str) -> ModelSpec:
    return next(spec for spec in MODELS if spec.name == name)


HUB_FOLDER_PREFIX = "models--"
HUB_SEPARATOR = "--"
SNAPSHOTS_FOLDER = "snapshots"


class ModelRole(StrEnum):
    EMBEDDING = "embedding"
    RERANKER = "reranker"


@dataclass(frozen=True)
class ModelFiles:
    name: str
    role: ModelRole
    repo: str
    revision: str
    files: dict[str, str]


EMBEDDING_FILES = ModelFiles(
    name=EMBEDDING_MODEL,
    role=ModelRole.EMBEDDING,
    repo="Qdrant/multilingual-e5-large-onnx",
    revision=EMBEDDING_MODEL_VERSION,
    files={
        "config.json": "1de8c3be1f344c0eefa4962480a006f8639f416dfafaa95a770e3cf4bceae6a4",
        "model.onnx": "1c09780c907c8a91a77a6ab1fd231f79e090d2907ca431223703dfebeed3d36c",
        "model.onnx_data": "0cf1883fee81c63819a44e2ba0efa51d4043d9759685a4ebebbde97e0623d15c",
        "special_tokens_map.json": "8c785abebea9ae3257b61681b4e6fd8365ceafde980c21970d001e834cf10835",
        "tokenizer.json": "f59925fcb90c92b894cb93e51bb9b4a6105c5c249fe54ce1c704420ac39b81af",
        "tokenizer_config.json": "f90024142df07163e5e6c5b9a6ad7c8c68b22a9112af11e3db4559a9ff90f737",
    },
)

RERANKER_FILES = ModelFiles(
    name=RERANKER_MODEL,
    role=ModelRole.RERANKER,
    repo="onnx-community/bge-reranker-v2-m3-ONNX",
    revision="6f5ff65298512715a1e669753bc754d2bc8f367b",
    files={
        "config.json": "122e922dcfed6503c8721e6fe1daf090340c3d95ca7f3aa3a72730b321a51cfd",
        "onnx/model.onnx": "faae32b124a9d54afb7e89b5e9896e03c18a9552d56d1d6b273a709a83012486",
        "onnx/model.onnx_data": "f009aa6c6cf21986fd7e0021fa66b20ccce27abc6900a57c7109c8496811bcbe",
        "special_tokens_map.json": "8c785abebea9ae3257b61681b4e6fd8365ceafde980c21970d001e834cf10835",
        "tokenizer.json": "8bf8afbfd11306bd872018c53bfdf2e160a56f8edbcf49933324404791c148d3",
        "tokenizer_config.json": "b87c8703482b0300d3da30e201519aa641f6a450f5eb5bf1e624afbf70c74d80",
    },
)

Downloader = Callable[[ModelFiles, Path], None]


def snapshot_dir(models_folder: Path, model: ModelFiles) -> Path:
    folder = HUB_FOLDER_PREFIX + model.repo.replace("/", HUB_SEPARATOR)
    return models_folder / folder / SNAPSHOTS_FOLDER / model.revision


def mismatched_files(models_dir: Path, model: ModelFiles) -> list[str]:
    folder = snapshot_dir(models_dir, model)
    return [
        name
        for name, expected in model.files.items()
        if not (folder / name).is_file() or _sha256(folder / name) != expected
    ]


def fastembed_download(model: ModelFiles, models_dir: Path) -> None:
    loader = TextEmbedding if model.role == ModelRole.EMBEDDING else TextCrossEncoder
    loader(model.name, cache_dir=str(models_dir), lazy_load=True)


def install_model(models_dir: Path, model: ModelFiles, download: Downloader = fastembed_download) -> Path:
    if mismatched_files(models_dir, model):
        download(model, models_dir)
    wrong = mismatched_files(models_dir, model)
    if wrong:
        raise ModelCheckFailed(
            f"{model.name} revision {model.revision}: missing or changed files {', '.join(wrong)}"
        )
    return snapshot_dir(models_dir, model)


def models_to_install(reranker: bool) -> list[ModelFiles]:
    return [EMBEDDING_FILES, RERANKER_FILES] if reranker else [EMBEDDING_FILES]
