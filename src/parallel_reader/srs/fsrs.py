"""FSRS-4.5 scheduler (SPEC §3 decision #6, §6 Review) — COMPLETE implementation.

Pure algorithm, no host dependency. Mirrored exactly in pwa/src/srs/fsrs.js
(parity enforced by tests/test_fsrs.py over a state grid — keep both in sync).

Simplifications vs Anki (documented, deliberate for v1):
- Day-granularity scheduling, no sub-day learning steps: "Again" makes the
  card due immediately (interval 0); everything else uses the FSRS interval.
- Default parameters from the open-spaced-repetition FSRS-4.5 release; per-user
  optimization is v2+. HOST CHECKBOX: sanity-compare a few transitions against
  py-fsrs (pip install fsrs) — see HANDOFF.md.

Ratings: 1=Again 2=Hard 3=Good 4=Easy.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

WEIGHTS = [0.4872, 1.4003, 3.7145, 13.8206, 5.1618, 1.2298, 0.8975, 0.031,
           1.6474, 0.1367, 1.0461, 2.1072, 0.0793, 0.3246, 1.587, 0.2272,
           2.8755]
DECAY = -0.5
FACTOR = 19.0 / 81.0
DEFAULT_RETENTION = 0.9
MAX_INTERVAL_DAYS = 36500


@dataclass
class CardState:
    stability: float
    difficulty: float
    reps: int = 0
    lapses: int = 0
    interval_days: int = 0
    # bookkeeping for callers (ISO timestamps managed by the store, not here)


def retrievability(elapsed_days: float, stability: float) -> float:
    if stability <= 0:
        return 0.0
    return (1.0 + FACTOR * max(elapsed_days, 0.0) / stability) ** DECAY


def interval_for(stability: float,
                 retention: float = DEFAULT_RETENTION) -> int:
    raw = stability / FACTOR * (retention ** (1.0 / DECAY) - 1.0)
    return max(1, min(MAX_INTERVAL_DAYS, round(raw)))


def _init_stability(rating: int) -> float:
    return max(WEIGHTS[rating - 1], 0.1)


def _init_difficulty(rating: int) -> float:
    # FSRS-4.5: linear in rating (the exponential form is FSRS-5, whose
    # weights are fitted differently — do not mix).
    d = WEIGHTS[4] - (rating - 3) * WEIGHTS[5]
    return min(max(d, 1.0), 10.0)


def _next_difficulty(d: float, rating: int) -> float:
    nd = d - WEIGHTS[6] * (rating - 3)
    nd = WEIGHTS[7] * _init_difficulty(4) + (1.0 - WEIGHTS[7]) * nd
    return min(max(nd, 1.0), 10.0)


def _next_recall_stability(d: float, s: float, r: float, rating: int) -> float:
    hard = WEIGHTS[15] if rating == 2 else 1.0
    easy = WEIGHTS[16] if rating == 4 else 1.0
    return s * (math.exp(WEIGHTS[8]) * (11.0 - d) * s ** (-WEIGHTS[9]) *
                math.expm1(WEIGHTS[10] * (1.0 - r)) * hard * easy + 1.0)


def _next_forget_stability(d: float, s: float, r: float) -> float:
    ns = (WEIGHTS[11] * d ** (-WEIGHTS[12]) *
          ((s + 1.0) ** WEIGHTS[13] - 1.0) * math.exp(WEIGHTS[14] * (1.0 - r)))
    return min(ns, s)


def review(state: Optional[CardState], rating: int,
           elapsed_days: float = 0.0,
           retention: float = DEFAULT_RETENTION) -> CardState:
    """Apply one review. state=None means a brand-new card."""
    if rating not in (1, 2, 3, 4):
        raise ValueError(f"rating must be 1-4, got {rating}")
    if state is None:
        s = _init_stability(rating)
        d = _init_difficulty(rating)
        return CardState(
            stability=s, difficulty=d, reps=1,
            lapses=1 if rating == 1 else 0,
            interval_days=0 if rating == 1 else interval_for(s, retention))
    r = retrievability(elapsed_days, state.stability)
    d = _next_difficulty(state.difficulty, rating)
    if rating == 1:
        s = _next_forget_stability(state.difficulty, state.stability, r)
        return CardState(stability=s, difficulty=d, reps=state.reps + 1,
                         lapses=state.lapses + 1, interval_days=0)
    s = _next_recall_stability(state.difficulty, state.stability, r, rating)
    return CardState(stability=s, difficulty=d, reps=state.reps + 1,
                     lapses=state.lapses, interval_days=interval_for(s, retention))
