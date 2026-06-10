from pathlib import Path

from parallel_reader.jmdict import link_tokens, load_jmdict
from parallel_reader.tokenize.base import Token

SYN = Path(__file__).resolve().parent.parent / "testdata" / "synthetic"


def test_load_mini_jmdict():
    jm = load_jmdict(SYN / "mini_jmdict.xml")
    assert len(jm.entries) > 200
    e = jm.lookup("望遠鏡")
    assert e and "telescope" in e.glosses[0]
    e2 = jm.lookup("ようこそ")   # kana-only entry
    assert e2 and e2.kanji is None


def test_link_tokens_by_lemma():
    jm = load_jmdict(SYN / "mini_jmdict.xml")
    tokens = [Token("言った", "言う", "いった", "verb", 0, 3)]
    link_tokens(tokens, jm)
    assert tokens[0].jmdict_id == jm.lookup("言う").jmdict_id


def test_link_multi_token_expression_longest_match():
    jm = load_jmdict(SYN / "mini_jmdict.xml")
    # 星見高校 deliberately split into two fake tokens: longest-match should
    # link both to the single JMdict entry for the full expression.
    tokens = [Token("星見", "星見", "ほしみ", "noun", 0, 2),
              Token("高校", "高校", "こうこう", "noun", 2, 4)]
    link_tokens(tokens, jm)
    full = jm.lookup("星見高校")
    assert tokens[0].jmdict_id == full.jmdict_id
    assert tokens[1].jmdict_id == full.jmdict_id
