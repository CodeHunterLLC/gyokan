"""Tokenizer interface (Spec §4 Stage 2).

Implementations:
- FixtureTokenizer (tokenize/fixture.py): deterministic longest-match over a
  ground-truth lexicon; used for tests and the synthetic book.
- FugashiTokenizer (tokenize/fugashi_adapter.py): fugashi + UniDic; HOST-ONLY
  (UniDic cannot be installed in the dev sandbox). Same contract.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Protocol


@dataclass
class Token:
    surface: str
    lemma: str
    reading_kana: str          # reading of THIS surface form, in hiragana/katakana
    pos: str                   # simplified POS tag (see docs/pos-tags.md)
    char_start: int            # offset into the paragraph text (inclusive)
    char_end: int              # offset (exclusive)
    conj_type: Optional[str] = None
    conj_form: Optional[str] = None
    jmdict_id: Optional[int] = None


class Tokenizer(Protocol):
    def tokenize(self, text: str) -> List[Token]:
        """Tokenize one paragraph of Japanese text into ordered Tokens.

        Tokens must tile the non-whitespace text: concatenating surfaces
        (plus skipped whitespace) reproduces the input. Punctuation becomes
        pos="punctuation" tokens. Unknown spans become pos="unknown" tokens
        (never an exception in production mode).
        """
        ...
