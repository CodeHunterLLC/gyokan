"""Deterministic kana → Hepburn romaji (SPEC §4 Stage 2: script toggles never
require inference). Handles digraphs (きゃ), sokuon (っ), chōon (ー), ん rules.
Kunrei is an open item (SPEC §11) — Hepburn only for now.
"""
from __future__ import annotations

_BASE = {
    "あ": "a", "い": "i", "う": "u", "え": "e", "お": "o",
    "か": "ka", "き": "ki", "く": "ku", "け": "ke", "こ": "ko",
    "が": "ga", "ぎ": "gi", "ぐ": "gu", "げ": "ge", "ご": "go",
    "さ": "sa", "し": "shi", "す": "su", "せ": "se", "そ": "so",
    "ざ": "za", "じ": "ji", "ず": "zu", "ぜ": "ze", "ぞ": "zo",
    "た": "ta", "ち": "chi", "つ": "tsu", "て": "te", "と": "to",
    "だ": "da", "ぢ": "ji", "づ": "zu", "で": "de", "ど": "do",
    "な": "na", "に": "ni", "ぬ": "nu", "ね": "ne", "の": "no",
    "は": "ha", "ひ": "hi", "ふ": "fu", "へ": "he", "ほ": "ho",
    "ば": "ba", "び": "bi", "ぶ": "bu", "べ": "be", "ぼ": "bo",
    "ぱ": "pa", "ぴ": "pi", "ぷ": "pu", "ぺ": "pe", "ぽ": "po",
    "ま": "ma", "み": "mi", "む": "mu", "め": "me", "も": "mo",
    "や": "ya", "ゆ": "yu", "よ": "yo",
    "ら": "ra", "り": "ri", "る": "ru", "れ": "re", "ろ": "ro",
    "わ": "wa", "ゐ": "i", "ゑ": "e", "を": "o", "ん": "n",
    "ぁ": "a", "ぃ": "i", "ぅ": "u", "ぇ": "e", "ぉ": "o",
    "ゔ": "vu",
}
_DIGRAPH = {
    "きゃ": "kya", "きゅ": "kyu", "きょ": "kyo",
    "ぎゃ": "gya", "ぎゅ": "gyu", "ぎょ": "gyo",
    "しゃ": "sha", "しゅ": "shu", "しょ": "sho",
    "じゃ": "ja", "じゅ": "ju", "じょ": "jo",
    "ちゃ": "cha", "ちゅ": "chu", "ちょ": "cho",
    "にゃ": "nya", "にゅ": "nyu", "にょ": "nyo",
    "ひゃ": "hya", "ひゅ": "hyu", "ひょ": "hyo",
    "びゃ": "bya", "びゅ": "byu", "びょ": "byo",
    "ぴゃ": "pya", "ぴゅ": "pyu", "ぴょ": "pyo",
    "みゃ": "mya", "みゅ": "myu", "みょ": "myo",
    "りゃ": "rya", "りゅ": "ryu", "りょ": "ryo",
    "うぃ": "wi", "うぇ": "we", "ふぁ": "fa", "ふぃ": "fi",
    "ふぇ": "fe", "ふぉ": "fo", "てぃ": "ti", "でぃ": "di",
    "ちぇ": "che", "しぇ": "she", "じぇ": "je", "つぁ": "tsa",
    "ゔぁ": "va", "ゔぃ": "vi", "ゔぇ": "ve", "ゔぉ": "vo",
}
_KATA_TO_HIRA = {chr(k): chr(k - 0x60) for k in range(0x30A1, 0x30F7)}


def _to_hiragana(text: str) -> str:
    return "".join(_KATA_TO_HIRA.get(c, c) for c in text)


def kana_to_romaji(kana: str) -> str:
    s = _to_hiragana(kana)
    out = []
    i, n = 0, len(s)
    while i < n:
        ch = s[i]
        if ch == "っ":
            nxt = None
            if i + 2 <= n and s[i + 1:i + 3] in _DIGRAPH:
                nxt = _DIGRAPH[s[i + 1:i + 3]]
            elif i + 1 < n and s[i + 1] in _BASE:
                nxt = _BASE[s[i + 1]]
            if nxt:
                out.append("t" if nxt.startswith("ch") else nxt[0])
            i += 1
            continue
        if ch == "ー":
            if out and out[-1] and out[-1][-1] in "aiueo":
                out.append(out[-1][-1])
            i += 1
            continue
        if i + 2 <= n and s[i:i + 2] in _DIGRAPH:
            out.append(_DIGRAPH[s[i:i + 2]])
            i += 2
            continue
        if ch == "ん":
            nxt_romaji = ""
            if i + 2 <= n and s[i + 1:i + 3] in _DIGRAPH:
                nxt_romaji = _DIGRAPH[s[i + 1:i + 3]]
            elif i + 1 < n and s[i + 1] in _BASE:
                nxt_romaji = _BASE[s[i + 1]]
            # Modified Hepburn: ん is always "n" (never "m"), with an
            # apostrophe before vowels/y to disambiguate (hon'ya vs honya).
            if nxt_romaji and nxt_romaji[0] in "aiueoy":
                out.append("n'")
            else:
                out.append("n")
            i += 1
            continue
        out.append(_BASE.get(ch, ch))
        i += 1
    return "".join(out)
