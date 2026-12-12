# -*- coding: utf-8 -*-
"""Опциональные эмбеддинги для RAG. По умолчанию — только FTS5."""
from __future__ import annotations

import logging
import os

log = logging.getLogger("angela_rag_semantic")


class E5Embedder:
    """intfloat/multilingual-e5-small через sentence-transformers."""

    def __init__(self, model_name: str = "intfloat/multilingual-e5-small"):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name)

    def encode(self, texts: list[str], query: bool = False) -> list[list[float]]:
        prefix = "query: " if query else "passage: "
        vecs = self.model.encode([prefix + t for t in texts], normalize_embeddings=True)
        return [list(map(float, v)) for v in vecs]


def load_embedder():
    if os.getenv("ANGELA_SEMANTIC", "0").lower() not in ("1", "true", "yes", "on"):
        return None
    try:
        return E5Embedder()
    except Exception as e:
        log.warning("semantic RAG unavailable, falling back to FTS: %s", e)
        return None
