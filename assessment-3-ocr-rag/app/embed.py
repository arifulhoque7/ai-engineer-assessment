"""Embeddings via BAAI/bge-m3 (multilingual) using sentence-transformers.

bge-m3 is loaded lazily as a process-wide singleton so:
    * importing this module is cheap (no model download at import time),
    * the model is loaded at most once per process.

bge-m3 produces 1024-dim dense embeddings and natively supports 100+ languages
including Bangla and English in a *shared* vector space, which is exactly what a
bilingual RAG corpus needs (a Bangla query can match an English chunk and vice
versa). Normalized embeddings are used so cosine similarity == dot product.
"""

from __future__ import annotations

import logging
import os
import threading
from typing import List, Optional

logger = logging.getLogger("embed")

MODEL_NAME = os.getenv("EMBED_MODEL", "BAAI/bge-m3")
EMBED_DIM = 1024  # bge-m3 dense embedding dimensionality

_model = None
_model_lock = threading.Lock()


def get_model():
    """Return the singleton SentenceTransformer model, loading it on first use."""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer  # lazy

                logger.info("Loading embedding model '%s' (first load is slow) ...", MODEL_NAME)
                _model = SentenceTransformer(MODEL_NAME)
                logger.info("Embedding model loaded.")
    return _model


def embed_texts(texts: List[str], batch_size: int = 16) -> List[List[float]]:
    """Embed a list of texts -> list of normalized 1024-dim float vectors."""
    if not texts:
        return []
    model = get_model()
    vectors = model.encode(
        texts,
        batch_size=batch_size,
        normalize_embeddings=True,  # so cosine == dot product
        show_progress_bar=False,
        convert_to_numpy=True,
    )
    return vectors.tolist()


def embed_query(text: str) -> List[float]:
    """Embed a single query string -> one normalized 1024-dim vector."""
    return embed_texts([text])[0]
