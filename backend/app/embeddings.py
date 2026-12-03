"""Pinned BGE embeddings. Runtime paths always use the local model cache."""

import hashlib
import math
from functools import lru_cache
from pathlib import Path

from fastembed import TextEmbedding
from huggingface_hub import snapshot_download

from backend.app.models import Job

MODEL_NAME = "BAAI/bge-small-en-v1.5"
MODEL_REPOSITORY = "Qdrant/bge-small-en-v1.5-onnx-Q"
MODEL_REVISION = "aa8f8b060edb00e03bfdd08813a2949946c8ba55"
MODEL_KEY = f"{MODEL_REPOSITORY}@{MODEL_REVISION}"
DIMENSIONS = 384
MODEL_FILES = [
    "config.json",
    "model_optimized.onnx",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
]
PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_CACHE = PROJECT_ROOT / "local_data" / "models"


class ModelUnavailable(RuntimeError):
    pass


def model_path(*, allow_download: bool = False) -> Path:
    """Resolve the exact revision; only the explicit download command uses network."""
    try:
        return Path(
            snapshot_download(
                repo_id=MODEL_REPOSITORY,
                revision=MODEL_REVISION,
                cache_dir=MODEL_CACHE,
                allow_patterns=MODEL_FILES,
                local_files_only=not allow_download,
            )
        )
    except Exception as error:
        if allow_download:
            raise
        raise ModelUnavailable(
            "Local embedding model is missing. Run "
            "`python -m backend.app.download_model` explicitly."
        ) from error


@lru_cache(maxsize=1)
def encoder() -> TextEmbedding:
    return TextEmbedding(
        model_name=MODEL_NAME,
        specific_model_path=str(model_path()),
        local_files_only=True,
    )


def document_text(job: Job) -> str:
    """Only listing facts go into retrieval; company identity is not a rank signal."""
    return "\n".join(
        [
            job.title,
            f"Role: {job.role}",
            f"Skills mentioned: {', '.join(job.skills)}",
            f"Location: {job.location}",
            f"Work mode: {job.work_mode}",
            job.description,
        ]
    )


def document_hash(job: Job) -> str:
    return hashlib.sha256(document_text(job).encode("utf-8")).hexdigest()


def unit_vector(values) -> list[float]:
    vector = [float(value) for value in values]
    if len(vector) != DIMENSIONS or not all(math.isfinite(x) for x in vector):
        raise ValueError("Embedding must contain 384 finite values")
    length = math.sqrt(math.fsum(x * x for x in vector))
    if length == 0:
        raise ValueError("Embedding cannot be zero")
    return [x / length for x in vector]


def embed_documents(jobs: list[Job]) -> list[list[float]]:
    return [unit_vector(vector) for vector in encoder().embed(map(document_text, jobs))]


@lru_cache(maxsize=256)
def embed_query(query: str) -> tuple[float, ...]:
    value = next(iter(encoder().embed([query])))
    return tuple(unit_vector(value))


def cosine(left: tuple[float, ...] | list[float], right: list[float]) -> float:
    if len(left) != DIMENSIONS or len(right) != DIMENSIONS:
        raise ValueError("Stored embedding has the wrong dimension")
    return math.fsum(float(a) * float(b) for a, b in zip(left, right))
