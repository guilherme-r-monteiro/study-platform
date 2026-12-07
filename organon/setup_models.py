import hashlib
import os
from pathlib import Path

import httpx
from pydantic import BaseModel, ConfigDict

from organon.errors import DownloadFailed, ErrorCode, OrganonError
from organon.speech.transcriber import WHISPER_MODEL_NAME

MODELS_FOLDER = "models"
TOPIC_MODEL_NAME = "paraphrase-multilingual-minilm-l12-v2"
FILE_URL = "https://huggingface.co/{repository}/resolve/{revision}/{name}"
PARTIAL_SUFFIX = ".part"
CHUNK_BYTES = 1024 * 1024
DOWNLOAD_TIMEOUT_S = 60.0


class ModelSpec(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    repository: str
    revision: str
    files: dict[str, str]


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
    url = FILE_URL.format(repository=spec.repository, revision=spec.revision, name=name)
    try:
        _fetch(url, partial)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)


def download_all(home: Path) -> list[str]:
    for spec in MODELS:
        folder = models_dir(home) / spec.name
        folder.mkdir(parents=True, exist_ok=True)
        for name, sha256 in spec.files.items():
            if not _matches(folder / name, sha256):
                _download(spec, folder, name)
    return [spec.name for spec in MODELS]


def verify_model(home: Path, spec: ModelSpec) -> None:
    folder = models_dir(home) / spec.name
    for name, sha256 in spec.files.items():
        if not _matches(folder / name, sha256):
            raise ModelCheckFailed(f"{spec.name}: {folder / name} is missing or its SHA-256 is wrong")


def verify_all(home: Path) -> list[str]:
    for spec in MODELS:
        verify_model(home, spec)
    return [spec.name for spec in MODELS]


def find_model(name: str) -> ModelSpec:
    return next(spec for spec in MODELS if spec.name == name)
