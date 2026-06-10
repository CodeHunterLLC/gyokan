"""Embedder protocol (SPEC §4 Stage 3)."""
from __future__ import annotations

from typing import List, Protocol

import numpy as np


class Embedder(Protocol):
    name: str

    def embed(self, texts: List[str], lang: str) -> "np.ndarray":
        """Return (len(texts), dim) float32 array, rows L2-normalized."""
        ...
