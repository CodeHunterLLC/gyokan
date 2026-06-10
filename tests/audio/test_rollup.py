from parallel_reader.audio.base import WordSpan
from parallel_reader.audio.rollup import normalize_words, rollup_words_to_paragraphs


def _words(text, start=0, step=300):
    out = []
    t = start
    for w in text.split():
        out.append(WordSpan(w, t, t + step))
        t += step
    return out


def test_normalize_strips_punct_and_case():
    assert normalize_words('"Morning, Haruka!"') == ["morning", "haruka"]
    assert normalize_words("it’s settled.") == ["it's", "settled"]


def test_clean_rollup_two_paragraphs():
    paragraphs = ["An April morning.", "The classroom was noisy."]
    words = _words("An April morning. The classroom was noisy.")
    out = rollup_words_to_paragraphs(words, paragraphs)
    assert [a.paragraph_index for a in out] == [0, 1]
    assert out[0].start_ms == 0 and len(out[0].words) == 3
    assert out[1].start_ms >= out[0].end_ms
    assert len(out[1].words) == 4


def test_rollup_tolerates_asr_junk():
    paragraphs = ["The sun set.", "A new day was beginning."]
    # narrator inserts "chapter two" + ASR junk between paragraphs
    words = _words("The sun set. chapter two umm A new day was beginning.")
    out = rollup_words_to_paragraphs(words, paragraphs)
    assert len(out[0].words) == 3
    assert out[1].words[0].word == "A"
    assert out[1].start_ms > out[0].end_ms


def test_unmatched_paragraph_interpolated():
    paragraphs = ["Hello world.", "未訳の段落 (no EN words at all)", "Good night."]
    words = _words("Hello world. Good night.")
    out = rollup_words_to_paragraphs(words, paragraphs)
    a, b, c = out
    assert a.words and c.words and not b.words
    assert a.end_ms <= b.start_ms < b.end_ms <= c.start_ms
    prev = 0
    for x in out:
        assert x.start_ms >= prev and x.end_ms > x.start_ms
        prev = x.end_ms
