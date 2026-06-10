"""inspect-epub + bundle doctor CLI commands."""
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

from parallel_reader.cli import main as cli_main
from parallel_reader.pipeline.runner import PipelineConfig
from parallel_reader.pipeline.runner import compile as run_compile

ROOT = Path(__file__).resolve().parent.parent
SYN = ROOT / "testdata" / "synthetic"


def _run(argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = cli_main(argv)
    return rc, buf.getvalue()


def _bundle(tmp_path, audio=False):
    cfg = PipelineConfig(
        jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
        bundle_path=tmp_path / "b.sqlite", tokenizer="fixture",
        lexicon_path=SYN / "lexicon.json", jmdict_path=SYN / "mini_jmdict.xml",
        embedder="lexicon", analysis=False, audio=audio)
    run_compile(cfg, log=lambda s: None).close()
    return tmp_path / "b.sqlite"


def test_inspect_epub_jp():
    rc, out = _run(["inspect-epub", str(SYN / "book_jp.epub")])
    assert rc == 0
    assert "detected   : jp" in out
    assert "chapters   : 2" in out
    assert "ground-truth furigana available" in out


def test_inspect_epub_hostile_divs():
    rc, out = _run(["inspect-epub",
                    str(ROOT / "testdata" / "hostile" / "divs_no_p.epub")])
    assert rc == 0 and "paragraphs : 3" in out


def test_doctor_clean_bundle(tmp_path):
    bundle = _bundle(tmp_path, audio=True)
    rc, out = _run(["doctor", str(bundle)])
    assert rc == 0, out
    assert out.strip().endswith("OK")


def test_doctor_finds_corruption(tmp_path):
    bundle = _bundle(tmp_path)
    import sqlite3
    db = sqlite3.connect(str(bundle))
    db.execute("UPDATE token SET char_end = char_end + 999 WHERE id = 1")
    db.execute("DELETE FROM paragraph WHERE id = "
               "(SELECT paragraph_id FROM token LIMIT 1)")
    db.execute("PRAGMA foreign_keys=OFF")
    db.commit()
    db.close()
    rc, out = _run(["doctor", str(bundle)])
    assert rc == 1
    assert "PROBLEM" in out
