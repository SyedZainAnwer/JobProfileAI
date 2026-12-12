"""Sentence-Transformers embeddings, loaded lazily and only in the worker / CLI.

`sentence-transformers` (and PyTorch) are an optional install (requirements-ml.txt). Without them, or with
EMBEDDINGS_ENABLED=false, `get_embedder()` returns None and matching runs without the semantic component.
"""

from __future__ import annotations

import logging
import math
import threading
from collections.abc import Sequence
from typing import Protocol

logger = logging.getLogger(__name__)


class Embedder(Protocol):
    model_name: str

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        """Unit-length vectors, one per text."""
        ...


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer  # optional dependency

        self.model_name = model_name
        self._model = SentenceTransformer(model_name, device="cpu")

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = self._model.encode(
            list(texts), batch_size=64, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True
        )
        return vectors.tolist()


_lock = threading.Lock()
_cache: dict[str, Embedder | None] = {}


def get_embedder(model_name: str, enabled: bool = True) -> Embedder | None:
    """The shared embedder, or None if disabled / not installed / failed to load (logged once)."""
    if not enabled:
        return None
    with _lock:
        if model_name not in _cache:
            try:
                logger.info("Loading embedding model %s (first use may download it)", model_name)
                _cache[model_name] = SentenceTransformerEmbedder(model_name)
            except ImportError:
                logger.warning(
                    "sentence-transformers is not installed; matching runs without semantic similarity. "
                    "Install it with: pip install -r requirements-ml.txt"
                )
                _cache[model_name] = None
            except Exception:
                logger.exception("Could not load embedding model %s; continuing without it", model_name)
                _cache[model_name] = None
        return _cache[model_name]


def embeddings_installed() -> bool:
    try:
        import importlib.util

        return importlib.util.find_spec("sentence_transformers") is not None
    except (ImportError, ValueError):
        return False


def similarity_matrix(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    """Cosine similarities for unit vectors (numpy when available)."""
    if not a or not b:
        return []
    try:
        import numpy as np

        return (np.asarray(a) @ np.asarray(b).T).tolist()
    except ImportError:
        return [[sum(x * y for x, y in zip(u, v, strict=True)) for v in b] for u in a]


def normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]
