"""Word→paragraph rollup for forced alignment (SPEC §4 Stage 5).

WhisperX yields a flat word list with timestamps; the bundle needs paragraph
spans (+ word spans for karaoke). This module is the REAL, TESTED half of the
WhisperX integration — the host only has to produce the word list.

Strategy: greedy monotonic matching of normalized transcript words against
normalized paragraph words. Robust to small ASR/text mismatches via a skip
budget; falls back to proportional splitting for paragraphs that match nothing
(e.g. front-matter the narrator skipped).
"""
from __future__ import annotations

import re
from typing import List, Sequence

from .base import ParagraphAlignment, WordSpan

_WORD_RE = re.compile(r"[a-z0-9']+")


def normalize_words(text: str) -> List[str]:
    return _WORD_RE.findall(text.lower().replace("’", "'"))


def rollup_words_to_paragraphs(words: Sequence[WordSpan],
                               paragraphs: Sequence[str],
                               skip_budget: int = 3) -> List[ParagraphAlignment]:
    """Assign transcript words to paragraphs in order.

    words: transcript word spans (already normalized or raw; we normalize).
    paragraphs: paragraph texts in reading order.
    skip_budget: max consecutive transcript words to discard while hunting for
    the next expected paragraph word (narrator asides, ASR junk).
    """
    out: List[ParagraphAlignment] = []
    wi, n = 0, len(words)
    for pi, text in enumerate(paragraphs):
        targets = normalize_words(text)
        collected: List[WordSpan] = []
        ti = 0
        while ti < len(targets) and wi < n:
            skipped = 0
            matched = False
            while wi + skipped < n and skipped <= skip_budget:
                cand = normalize_words(words[wi + skipped].word)
                if cand and cand[0] == targets[ti]:
                    collected.extend(words[wi:wi + skipped + 1]
                                     if skipped == 0 else [words[wi + skipped]])
                    wi += skipped + 1
                    ti += 1
                    matched = True
                    break
                skipped += 1
            if not matched:
                ti += 1   # paragraph word missing from transcript: move on
        if collected:
            out.append(ParagraphAlignment(
                paragraph_index=pi,
                start_ms=collected[0].start_ms,
                end_ms=collected[-1].end_ms,
                words=collected))
        else:
            out.append(ParagraphAlignment(pi, -1, -1, []))   # fixed below

    # Fill unmatched paragraphs by interpolating between matched neighbours.
    last_end = 0
    for i, a in enumerate(out):
        if a.start_ms >= 0:
            last_end = a.end_ms
            continue
        nxt = next((b.start_ms for b in out[i + 1:] if b.start_ms >= 0),
                   last_end + 1000)
        a.start_ms, a.end_ms = last_end, max(nxt, last_end + 1)
        last_end = a.end_ms
    # enforce monotonic non-overlap
    prev_end = 0
    for a in out:
        if a.start_ms < prev_end:
            a.start_ms = prev_end
        if a.end_ms <= a.start_ms:
            a.end_ms = a.start_ms + 1
        prev_end = a.end_ms
    return out
