"""Tokenizer contract on real fugashi+UniDic — activates after
`pip install fugashi unidic && python -m unidic download`."""
import pytest

pytest.importorskip("fugashi")

from parallel_reader.tokenize.fugashi_adapter import FugashiTokenizer  # noqa: E402

SAMPLES = [
    "星野ハルカは星見高校の二年生だ。",
    "「猫の手も借りたいくらい忙しいの。天文部、入らない？」",
    "子供のころ、何度も引っ越した。友達を作る時間がなかった。",
]


@pytest.fixture(scope="module")
def tok():
    return FugashiTokenizer()


def test_tokens_tile_text(tok):
    for text in SAMPLES:
        tokens = tok.tokenize(text)
        rebuilt = "".join(t.surface for t in tokens)
        assert rebuilt.replace(" ", "") == text.replace(" ", ""), text
        for t in tokens:
            assert text[t.char_start:t.char_end] == t.surface


def test_readings_are_kana(tok):
    import re
    kana = re.compile(r"^[ぁ-んァ-ヶー]*$")
    for text in SAMPLES:
        for t in tok.tokenize(text):
            if t.pos not in ("punctuation", "unknown"):
                assert kana.match(t.reading_kana), (t.surface, t.reading_kana)


def test_pos_tags_in_simplified_set(tok):
    allowed = {"noun", "proper-noun", "pronoun", "verb", "i-adjective",
               "na-adjective", "adverb", "particle", "auxiliary",
               "conjunction", "determiner", "interjection", "suffix",
               "number", "expression", "punctuation", "unknown", "prefix"}
    unknown_count = total = 0
    for text in SAMPLES:
        for t in tok.tokenize(text):
            total += 1
            assert t.pos in allowed, (t.surface, t.pos)
            unknown_count += t.pos == "unknown"
    assert unknown_count / total < 0.1, "too many unmapped POS — extend _POS_MAP"


def test_lemma_for_conjugated_verb(tok):
    tokens = tok.tokenize("ハルカは何も言わなかった。")
    lemmas = {t.lemma for t in tokens}
    assert any(l.startswith("言") for l in lemmas)
