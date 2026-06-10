"""Deterministic lexicon-backed tokenizer for tests and the synthetic book.

Longest-match over a lexicon of {surface -> token info}. Punctuation runs are
merged into single tokens. Unknown spans are emitted as pos="unknown" tokens
(or raise in strict mode, used by the fixture coverage test).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from .base import Token

PUNCT_CHARS = set("。、！？!?…‥・「」『』（）()［］[]｛｝{}：:；;〜～ー―—－-“”\"'’‘  \t\n\r．，,.")
# NOTE: ー is also a long-vowel mark inside katakana words; the lexicon match for
# katakana words (ピーク, ドア…) runs first, so bare ー only matches as punctuation
# when it is genuinely standalone.


class FixtureTokenizer:
    def __init__(self, lexicon: Dict[str, dict], strict: bool = False):
        self._lex = lexicon
        self._strict = strict
        self._maxlen = max((len(s) for s in lexicon), default=1)

    @classmethod
    def from_json(cls, path: "Path | str", strict: bool = False) -> "FixtureTokenizer":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls({e["surface"]: e for e in data["entries"]}, strict=strict)

    def tokenize(self, text: str) -> List[Token]:
        tokens: List[Token] = []
        i, n = 0, len(text)
        while i < n:
            ch = text[i]
            if ch.isspace():
                i += 1
                continue
            # lexicon longest match first (so katakana words beat punctuation ー)
            match = None
            for ln in range(min(self._maxlen, n - i), 0, -1):
                cand = text[i:i + ln]
                if cand in self._lex:
                    match = cand
                    break
            if match is not None:
                e = self._lex[match]
                tokens.append(Token(
                    surface=match, lemma=e["lemma"], reading_kana=e["reading"],
                    pos=e["pos"], char_start=i, char_end=i + len(match),
                    conj_type=e.get("conj_type"), conj_form=e.get("conj_form"),
                    jmdict_id=e.get("jmdict_id"),
                ))
                i += len(match)
                continue
            if ch in PUNCT_CHARS:
                j = i + 1
                while j < n and text[j] in PUNCT_CHARS and text[j] not in "「『（(［[":
                    # don't swallow an opening bracket into a closing-punct run
                    j += 1
                if ch in "「『（(［[":
                    j = i + 1
                tokens.append(Token(surface=text[i:j], lemma=text[i:j],
                                    reading_kana="", pos="punctuation",
                                    char_start=i, char_end=j))
                i = j
                continue
            if self._strict:
                ctx = text[max(0, i - 10):i + 10]
                raise ValueError(f"unknown span at {i}: ...{ctx}... (char {ch!r})")
            j = i + 1
            tokens.append(Token(surface=text[i:j], lemma=text[i:j], reading_kana="",
                                pos="unknown", char_start=i, char_end=j))
            i = j
        return tokens
