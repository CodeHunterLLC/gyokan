"""Parser hardening against real-world EPUB weirdness (fixtures committed;
regenerate with scripts/build_hostile_epubs.py)."""
from pathlib import Path

from parallel_reader.epub.reader import parse_epub

HOSTILE = Path(__file__).resolve().parent.parent / "testdata" / "hostile"


def test_epub2_ncx_html_entities_and_ghost_spine_item():
    book = parse_epub(HOSTILE / "epub2_ncx.epub")
    assert book.title == "Hostile EPUB2"
    assert len(book.chapters) == 2            # ghost spine item skipped
    ch1 = book.chapters[0]
    assert ch1.title == "Chapter One" or "Chapter" in ch1.title
    assert len(ch1.paragraphs) == 2
    assert "—" in ch1.paragraphs[0].text      # &mdash; mapped
    assert "…" in ch1.paragraphs[0].text      # &hellip; mapped
    assert book.chapters[1].title == "Chapter Two"


def test_div_paragraph_fallback():
    book = parse_epub(HOSTILE / "divs_no_p.epub")
    assert len(book.chapters) == 1
    paras = book.chapters[0].paragraphs
    assert [p.text for p in paras] == [
        "星野ハルカは星見高校の二年生だ。",       # nested spans flattened
        "「おはよう、ハルカ！」",                  # <em> flattened
        "教室はいつもより騒がしかった。",          # empty decoration div skipped
    ]
    assert book.chapters[0].title == "第一章"


def test_messy_ruby_rb_rp_and_nested():
    book = parse_epub(HOSTILE / "messy_ruby.epub")
    paras = book.chapters[0].paragraphs
    assert paras[0].text == "望遠鏡を見た。"          # rp brackets stripped
    r0 = paras[0].ruby[0]
    assert (r0.base, r0.reading) == ("望遠鏡", "ぼうえんきょう")
    assert paras[0].text[r0.char_start:r0.char_end] == "望遠鏡"
    assert paras[1].text == "彼は月島レンと言った。"
    bases = [(r.base, r.reading) for r in paras[1].ruby]
    assert ("月島", "つきしま") in bases
    assert ("言", "い") in bases
