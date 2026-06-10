"""fugashi + UniDic tokenizer — HOST-ONLY (UniDic ~1 GB, uninstallable here).

STUB STATUS: written to the Tokenizer contract but never executed. Tests the
real impl must pass: tests/test_tokenizer_contract.py with PR_TOKENIZER=fugashi.
See HANDOFF.md for install steps and verification.
"""
from __future__ import annotations

from typing import List

from .base import Token

# UniDic pos1 → simplified tag (docs/pos-tags.md)
_POS_MAP = {
    "名詞": "noun", "固有名詞": "proper-noun", "代名詞": "pronoun",
    "動詞": "verb", "形容詞": "i-adjective", "形状詞": "na-adjective",
    "副詞": "adverb", "助詞": "particle", "助動詞": "auxiliary",
    "接続詞": "conjunction", "連体詞": "determiner", "感動詞": "interjection",
    "接尾辞": "suffix", "数詞": "number", "補助記号": "punctuation",
    "記号": "punctuation",
}


def _kata_to_hira(s: str) -> str:
    return "".join(chr(ord(c) - 0x60) if 0x30A1 <= ord(c) <= 0x30F6 else c
                   for c in s)


class FugashiTokenizer:
    def __init__(self):
        try:
            from fugashi import Tagger
        except ImportError as e:  # pragma: no cover
            raise RuntimeError(
                "fugashi/UniDic not installed — host-machine work "
                "(see HANDOFF.md)") from e
        self._tagger = Tagger()

    def tokenize(self, text: str) -> List[Token]:  # pragma: no cover (host-only)
        tokens: List[Token] = []
        cursor = 0
        for word in self._tagger(text):
            surface = word.surface
            start = text.find(surface, cursor)
            if start < 0:
                start = cursor
            f = word.feature
            pos1 = getattr(f, "pos1", "") or ""
            pos2 = getattr(f, "pos2", "") or ""
            pos = _POS_MAP.get(pos2 if pos2 in _POS_MAP else pos1, "unknown")
            kana = getattr(f, "kana", None) or surface
            tokens.append(Token(
                surface=surface,
                lemma=getattr(f, "lemma", None) or surface,
                reading_kana=_kata_to_hira(kana),
                pos=pos,
                char_start=start,
                char_end=start + len(surface),
                conj_type=getattr(f, "cType", None) or None,
                conj_form=getattr(f, "cForm", None) or None,
            ))
            cursor = start + len(surface)
        return tokens
