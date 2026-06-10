"""Deterministic cross-lingual embedder for tests/synthetic books.

Projects both languages into a shared bag-of-English-words space:
- EN paragraphs: their own content words.
- JP paragraphs: the English gloss words of each token's lexicon entry.
Words are hash-folded into a fixed-dim vector and L2-normalized, so cosine
similarity behaves like a (crude) LaBSE: true translation pairs score high,
dropped/added paragraphs score low against everything. No network, no models.

HOST NOTE: production uses embed/labse.py (sentence-transformers LaBSE).
"""
from __future__ import annotations

import hashlib
import re
from typing import List

import numpy as np

from ..tokenize.fixture import FixtureTokenizer

_DIM = 512
_EN_STOP = {
    "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "at", "for",
    "with", "was", "were", "is", "are", "be", "been", "had", "has", "have",
    "it", "its", "he", "his", "she", "her", "they", "their", "them", "him",
    "i", "you", "we", "me", "my", "your", "our", "that", "this", "these",
    "from", "by", "as", "so", "too", "up", "out", "into", "over", "would",
    "did", "do", "does", "not", "no", "s", "t", "d", "ll", "re", "m",
}
_CONTENT_POS = {"noun", "proper-noun", "verb", "i-adjective", "na-adjective",
                "adverb", "number", "expression", "interjection"}


def _fold(words: List[str]) -> np.ndarray:
    v = np.zeros(_DIM, dtype=np.float32)
    for w in words:
        h = int.from_bytes(hashlib.md5(w.encode()).digest()[:4], "little")
        v[h % _DIM] += 1.0
    norm = float(np.linalg.norm(v))
    return v / norm if norm > 0 else v


def _stem(w: str) -> str:
    """Naive suffix stripper — just enough to match glosses to running text."""
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3 and not w.endswith("ss"):
            w = w[: -len(suf)]
            break
    if len(w) > 3 and w.endswith("e"):   # observe/observing -> observ
        w = w[:-1]
    return w


def _en_words(text: str) -> List[str]:
    words = re.findall(r"[a-z]+", text.lower())
    return [_stem(w) for w in words if w not in _EN_STOP]


class LexiconEmbedder:
    name = "lexicon-bag-v1"

    def __init__(self, tokenizer: FixtureTokenizer, gloss_by_jmdict_id: dict):
        self._tok = tokenizer
        self._gloss = gloss_by_jmdict_id

    def embed(self, texts: List[str], lang: str) -> np.ndarray:
        rows = []
        for text in texts:
            if lang == "en":
                rows.append(_fold(_en_words(text)))
            else:
                words: List[str] = []
                for t in self._tok.tokenize(text):
                    if t.pos in _CONTENT_POS and t.jmdict_id in self._gloss:
                        words.extend(_en_words(" ".join(self._gloss[t.jmdict_id])))
                rows.append(_fold(words))
        return np.vstack(rows) if rows else np.zeros((0, _DIM), dtype=np.float32)
