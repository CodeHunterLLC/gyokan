from parallel_reader.romaji import kana_to_romaji


def test_basic():
    assert kana_to_romaji("さくら") == "sakura"
    assert kana_to_romaji("ほしみこうこう") == "hoshimikoukou"


def test_digraphs_and_sokuon():
    assert kana_to_romaji("きょうしつ") == "kyoushitsu"
    assert kana_to_romaji("ちぇっくした") == "chekkushita"
    assert kana_to_romaji("いっしょ") == "issho"
    assert kana_to_romaji("ひっこした") == "hikkoshita"


def test_n_rules():
    assert kana_to_romaji("せんせい") == "sensei"
    assert kana_to_romaji("てんもんぶ") == "tenmonbu"
    assert kana_to_romaji("しんぶん") == "shinbun"      # modified Hepburn: always n
    assert kana_to_romaji("ほんや") == "hon'ya"          # n before y -> n'


def test_katakana_and_choon():
    assert kana_to_romaji("ドア") == "doa"
    assert kana_to_romaji("ぴーく") == "piiku"
    assert kana_to_romaji("ペルセウス") == "peruseusu"
