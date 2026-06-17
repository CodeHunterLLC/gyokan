"""/ask model preference (SPEC §6 Settings): prefer reorders the chain."""
from pathlib import Path

from parallel_reader.api.ask import AskRequest, AskService
from parallel_reader.llm.chain import ChainClient
from parallel_reader.llm.mock import StaticMock
from parallel_reader.pipeline.runner import PipelineConfig
from parallel_reader.pipeline.runner import compile as run_compile

ROOT = Path(__file__).resolve().parent.parent
SYN = ROOT / "testdata" / "synthetic"


def _bundle(tmp_path):
    cfg = PipelineConfig(
        jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
        bundle_path=tmp_path / "synthetic.sqlite", tokenizer="fixture",
        lexicon_path=SYN / "lexicon.json", jmdict_path=SYN / "mini_jmdict.xml",
        embedder="lexicon", analysis=False)
    run_compile(cfg, log=lambda s: None).close()


def _svc(tmp_path):
    chain = ChainClient([
        StaticMock("gemini answer", name="gemini:2.5-flash"),
        StaticMock("openrouter answer", name="openrouter:free"),
    ])
    return AskService(tmp_path, chain=chain)


def test_prefer_cloud_puts_gemini_first(tmp_path):
    _bundle(tmp_path)
    svc = _svc(tmp_path)
    r = svc.ask(AskRequest("synthetic", "paragraph", 1, "q1",
                           prefer="cloud"))
    assert r["model"] == "gemini:2.5-flash"


def test_prefer_local_puts_openrouter_first(tmp_path):
    _bundle(tmp_path)
    svc = _svc(tmp_path)
    assert svc.ask(AskRequest("synthetic", "paragraph", 1, "q2",
                              prefer="local"))["model"].startswith("openrouter")
    assert svc.ask(AskRequest("synthetic", "paragraph", 1, "q3")
                   )["model"].startswith("gemini")


def test_bogus_prefer_ignored(tmp_path):
    _bundle(tmp_path)
    svc = _svc(tmp_path)
    assert svc.ask(AskRequest("synthetic", "paragraph", 1, "q4",
                              prefer="quantum"))["model"].startswith("gemini")
