"""Micro book: two-sentence EPUB pair — fast interactive smoke fixture."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MICRO = ROOT / "testdata" / "micro"
PY = ROOT / ".venv" / "Scripts" / "python.exe"


@pytest.fixture(scope="module")
def micro_epubs():
    subprocess.run([str(PY if PY.exists() else sys.executable),
                    "scripts/build_micro_book.py"],
                   cwd=ROOT, check=True,
                   env={**__import__("os").environ, "PYTHONPATH": "src"})
    return MICRO


def test_micro_epubs_have_two_paragraphs(micro_epubs):
    from parallel_reader.epub.reader import parse_epub
    jp = parse_epub(micro_epubs / "book_jp.epub")
    en = parse_epub(micro_epubs / "book_en.epub")
    assert len(jp.chapters) == 1 and len(en.chapters) == 1
    assert len(jp.chapters[0].paragraphs) == 2
    assert len(en.chapters[0].paragraphs) == 2
    assert "星" in jp.chapters[0].paragraphs[0].text
    truth = json.loads((micro_epubs / "alignment_truth.json").read_text("utf-8"))
    assert len(truth) == 2
    assert all(t["relation"] == "1to1" for t in truth)


def test_micro_compile_fixture_fast(tmp_path, micro_epubs):
    """CI-fast path: fixture tokenizer not required — structure-only via lexicon."""
    from parallel_reader.pipeline.runner import PipelineConfig, compile

    cfg = PipelineConfig(
        jp_epub=micro_epubs / "book_jp.epub",
        en_epub=micro_epubs / "book_en.epub",
        bundle_path=tmp_path / "micro.sqlite",
        tokenizer="fixture",
        lexicon_path=ROOT / "testdata" / "synthetic" / "lexicon.json",
        jmdict_path=ROOT / "testdata" / "synthetic" / "mini_jmdict.xml",
        embedder="lexicon", analysis=False)
    compile(cfg, log=lambda s: None).close()
    out = subprocess.run(
        [str(PY if PY.exists() else sys.executable), "-m", "parallel_reader",
         "doctor", str(tmp_path / "micro.sqlite")],
        cwd=ROOT, capture_output=True, text=True,
        env={**__import__("os").environ, "PYTHONPATH": "src"})
    assert out.returncode == 0
    assert "OK" in out.stdout


@pytest.mark.skipif(
    __import__("importlib").util.find_spec("fugashi") is None,
    reason="fugashi not installed")
@pytest.mark.skipif(
    __import__("importlib").util.find_spec("sentence_transformers") is None,
    reason="sentence-transformers not installed")
def test_micro_compile_fugashi_real_path(tmp_path, micro_epubs):
    """Host path: real tokenizer + full JMdict — same as interactive demo."""
    jmdict = ROOT / "data" / "JMdict_e.xml"
    if not jmdict.exists():
        pytest.skip("JMdict not fetched — run scripts/fetch_data.py")
    from parallel_reader.pipeline.runner import PipelineConfig, compile

    cfg = PipelineConfig(
        jp_epub=micro_epubs / "book_jp.epub",
        en_epub=micro_epubs / "book_en.epub",
        bundle_path=tmp_path / "micro_fugashi.sqlite",
        tokenizer="fugashi",
        jmdict_path=jmdict,
        embedder="labse", analysis=False)
    b = compile(cfg, log=lambda s: None)
    n = b.db.execute(
        "SELECT COUNT(*) FROM paragraph WHERE lang='jp'").fetchone()[0]
    b.close()
    assert n == 2
