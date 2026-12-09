from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

import numpy as np
from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder

from organon.errors import ErrorCode, Invalid
from organon.settings import load_settings

EMBEDDING_MODEL = "intfloat/multilingual-e5-large"
EMBEDDING_MODEL_VERSION = "ac6781cd1cf88b8306a536d7c9d18a5bd57cc14b"
RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"
RERANK_DEFAULT = False
MODELS_FOLDER = "models"
VECTOR_TYPE = np.float32

EmbedKind = Literal["query", "passage"]


@dataclass(frozen=True)
class ModelPrompts:
    query_prefix: str = ""
    passage_prefix: str = ""
    task_aware: bool = False


MODEL_PROMPTS: dict[str, ModelPrompts] = {
    "intfloat/multilingual-e5-large": ModelPrompts("query: ", "passage: "),
    "jinaai/jina-embeddings-v3": ModelPrompts(task_aware=True),
}


def models_dir() -> Path:
    return load_settings().home / MODELS_FOLDER


def normalized(vector: np.ndarray) -> np.ndarray:
    as_float = np.asarray(vector, dtype=VECTOR_TYPE)
    norm = float(np.linalg.norm(as_float))
    return as_float / norm if norm else as_float


def _raw_vectors(model: TextEmbedding, prompts: ModelPrompts, texts: list[str], kind: EmbedKind) -> Iterable[np.ndarray]:
    if prompts.task_aware:
        return model.query_embed(texts) if kind == "query" else model.passage_embed(texts)
    prefix = prompts.query_prefix if kind == "query" else prompts.passage_prefix
    return model.embed([prefix + text for text in texts])


def encode(model: TextEmbedding, model_name: str, texts: list[str], kind: EmbedKind) -> list[np.ndarray]:
    prompts = MODEL_PROMPTS.get(model_name, ModelPrompts())
    return [normalized(vector) for vector in _raw_vectors(model, prompts, texts, kind)]


@lru_cache(maxsize=1)
def _model() -> TextEmbedding:
    try:
        return TextEmbedding(EMBEDDING_MODEL, cache_dir=str(models_dir()), local_files_only=True)
    except ValueError as error:
        raise Invalid(
            ErrorCode.MODEL_NOT_INSTALLED, f"the model {EMBEDDING_MODEL} is not downloaded: run organon setup"
        ) from error


@lru_cache(maxsize=1)
def _reranker() -> TextCrossEncoder:
    try:
        return TextCrossEncoder(RERANKER_MODEL, cache_dir=str(models_dir()), local_files_only=True)
    except ValueError as error:
        raise Invalid(
            ErrorCode.RERANKER_NOT_INSTALLED,
            f"the reranker {RERANKER_MODEL} is not downloaded: run organon setup --reranker",
            "rerank",
        ) from error


def embed(texts: list[str], kind: EmbedKind) -> list[np.ndarray]:
    if not texts:
        return []
    return encode(_model(), EMBEDDING_MODEL, texts, kind)


def rerank(query: str, texts: list[str]) -> list[float]:
    if not texts:
        return []
    return [float(score) for score in _reranker().rerank(query, texts)]
