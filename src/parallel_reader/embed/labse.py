"""LaBSE embedder — HOST-ONLY (model ~1.8 GB; cannot download in dev sandbox).

Contract: same as LexiconEmbedder. Tests the real impl must pass:
tests/test_align.py (swap embedder via PR_EMBEDDER=labse) — alignment of the
synthetic book must reach the same relation accuracy the fixture embedder does.
"""
from __future__ import annotations

from typing import List


class LaBSEEmbedder:
    name = "labse"

    def __init__(self, model_name: str = "sentence-transformers/LaBSE"):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as e:  # pragma: no cover
            raise RuntimeError(
                "sentence-transformers not installed — LaBSE is host-machine "
                "work; use LexiconEmbedder for tests (see HANDOFF.md)") from e
        self._model = SentenceTransformer(model_name)

    def embed(self, texts: List[str], lang: str):  # lang unused by LaBSE
        return self._model.encode(texts, normalize_embeddings=True,
                                  convert_to_numpy=True)
