"""Monotonic DP paragraph aligner (SPEC §4 Stage 3, decision #5).

hunalign-style dynamic programming over embedding cosine similarity, allowing
1↔1, 2↔1 (merge), 1↔2 (split), 1↔0 (JP dropped), 0↔1 (EN added) operations.
Low confidence is a FEATURE (translator liberties), never an error.

Scoring:
- 1:1 gains cos(jp_i, en_j)
- merge/split gain cos(combined, target) minus a small penalty (prefer 1:1 ties)
- gaps gain GAP_SCORE; a paragraph pairs only when it beats leaving both unpaired
Confidence: cosine clipped to [0,1] for paired groups; 0.0 for gap groups
(meaning "no counterpart found" — the UI surfaces these as liberties).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence

import numpy as np

# Scores are weighted by paragraphs consumed (hunalign-style), so multi-
# paragraph ops compete fairly with 1to1+gap decompositions:
#   1to1  : 2*cos - PAIR_COST          (consumes 2 paragraphs)
#   merge : 3*cos - PAIR_COST - MERGE_PENALTY   (consumes 3)
#   split : 3*cos - PAIR_COST - MERGE_PENALTY   (consumes 3)
#   gap   : GAP_SCORE                  (consumes 1)
# PAIR_COST sets the "pair only if cos beats ~(PAIR_COST/2 + GAP)" floor, which
# keeps true drops/additions from soaking up each other.
# Merge/split are additionally GATED: the combined embedding must beat both
# single-sided cosines by GATE_MARGIN, i.e. the second paragraph must add real
# signal — otherwise a gap/1to1 decomposition is structurally preferred. This
# stops drops/additions from being absorbed into greedy merges.
PAIR_COST = 0.16
MERGE_PENALTY = 0.05
GAP_SCORE = 0.04
GATE_MARGIN = 0.005


@dataclass
class AlignedGroup:
    jp: List[int]              # paragraph indices (within chapter), may be empty
    en: List[int]
    relation: str              # 1to1 | merge | split | jp_only | en_only
    confidence: float


def _cos(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(a, b))


def _combine(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    v = a + b
    n = float(np.linalg.norm(v))
    return v / n if n > 0 else v


def align_chapter(jp_emb: "np.ndarray", en_emb: "np.ndarray") -> List[AlignedGroup]:
    n, m = len(jp_emb), len(en_emb)
    NEG = float("-inf")
    dp = np.full((n + 1, m + 1), NEG, dtype=np.float64)
    back = {}
    dp[0][0] = 0.0
    for i in range(n + 1):
        for j in range(m + 1):
            cur = dp[i][j]
            if cur == NEG:
                continue
            if i < n and j < m:
                s = cur + 2.0 * _cos(jp_emb[i], en_emb[j]) - PAIR_COST
                if s > dp[i + 1][j + 1]:
                    dp[i + 1][j + 1] = s
                    back[(i + 1, j + 1)] = ("1to1", i, j)
            if i + 1 < n and j < m:
                comb = _cos(_combine(jp_emb[i], jp_emb[i + 1]), en_emb[j])
                gate = comb > max(_cos(jp_emb[i], en_emb[j]),
                                  _cos(jp_emb[i + 1], en_emb[j])) + GATE_MARGIN
                s = cur + 3.0 * comb - PAIR_COST - MERGE_PENALTY if gate else NEG
                if s > dp[i + 2][j + 1]:
                    dp[i + 2][j + 1] = s
                    back[(i + 2, j + 1)] = ("merge", i, j)
            if i < n and j + 1 < m:
                comb = _cos(jp_emb[i], _combine(en_emb[j], en_emb[j + 1]))
                gate = comb > max(_cos(jp_emb[i], en_emb[j]),
                                  _cos(jp_emb[i], en_emb[j + 1])) + GATE_MARGIN
                s = cur + 3.0 * comb - PAIR_COST - MERGE_PENALTY if gate else NEG
                if s > dp[i + 1][j + 2]:
                    dp[i + 1][j + 2] = s
                    back[(i + 1, j + 2)] = ("split", i, j)
            if i < n:
                s = cur + GAP_SCORE
                if s > dp[i + 1][j]:
                    dp[i + 1][j] = s
                    back[(i + 1, j)] = ("jp_only", i, j)
            if j < m:
                s = cur + GAP_SCORE
                if s > dp[i][j + 1]:
                    dp[i][j + 1] = s
                    back[(i, j + 1)] = ("en_only", i, j)

    groups: List[AlignedGroup] = []
    i, j = n, m
    while (i, j) != (0, 0):
        op, pi, pj = back[(i, j)]
        if op == "1to1":
            conf = max(0.0, min(1.0, _cos(jp_emb[pi], en_emb[pj])))
            groups.append(AlignedGroup([pi], [pj], "1to1", conf))
            i, j = i - 1, j - 1
        elif op == "merge":
            conf = max(0.0, min(1.0, _cos(_combine(jp_emb[pi], jp_emb[pi + 1]),
                                          en_emb[pj])))
            groups.append(AlignedGroup([pi, pi + 1], [pj], "merge", conf))
            i, j = i - 2, j - 1
        elif op == "split":
            conf = max(0.0, min(1.0, _cos(jp_emb[pi],
                                          _combine(en_emb[pj], en_emb[pj + 1]))))
            groups.append(AlignedGroup([pi], [pj, pj + 1], "split", conf))
            i, j = i - 1, j - 2
        elif op == "jp_only":
            groups.append(AlignedGroup([pi], [], "jp_only", 0.0))
            i = i - 1
        else:
            groups.append(AlignedGroup([], [pj], "en_only", 0.0))
            j = j - 1
    groups.reverse()
    return groups
