from pathlib import Path

from parallel_reader.api.ask import AskRequest, AskService
from parallel_reader.llm.chain import ChainClient
from parallel_reader.llm.mock import (EchoAnalysisMock, FailingMock,
                                      StaticMock)
from parallel_reader.llm.base import TransportError
from parallel_reader.pipeline.runner import PipelineConfig
from parallel_reader.pipeline.runner import compile as run_compile

ROOT = Path(__file__).resolve().parent.parent
SYN = ROOT / "testdata" / "synthetic"


def _bundle(tmp_path):
    cfg = PipelineConfig(
        jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
        bundle_path=tmp_path / "synthetic.sqlite", tokenizer="fixture",
        lexicon_path=SYN / "lexicon.json", jmdict_path=SYN / "mini_jmdict.xml",
        embedder="lexicon", llm_chain=ChainClient([EchoAnalysisMock()]))
    run_compile(cfg, log=lambda s: None).close()


def test_ask_paragraph_caches_answer(tmp_path):
    _bundle(tmp_path)
    # ollama-unreachable-by-default simulated: first client fails, cloud answers
    chain = ChainClient([FailingMock(TransportError, name="ollama:down"),
                         StaticMock("カラオケ context answer", name="cloud:mock")])
    svc = AskService(tmp_path, chain=chain)
    import sqlite3
    db = sqlite3.connect(str(tmp_path / "synthetic.sqlite"))
    pid = db.execute("SELECT MIN(id) FROM paragraph WHERE lang='jp'").fetchone()[0]
    db.close()
    req = AskRequest(bundle_id="synthetic", scope_type="paragraph",
                     scope_id=pid, question="What nuance does this carry?")
    r1 = svc.ask(req)
    assert r1["cached"] is False and r1["model"] == "cloud:mock"
    r2 = svc.ask(req)
    assert r2["cached"] is True and r2["answer"] == r1["answer"]
    # same question, different whitespace/case -> still a cache hit
    req2 = AskRequest("synthetic", "paragraph", pid,
                      "what  nuance does this CARRY?")
    assert svc.ask(req2)["cached"] is True


def test_ask_token_scope_builds_context(tmp_path):
    _bundle(tmp_path)
    captured = {}

    class CapturingMock:
        name = "mock:capture"
        def generate(self, prompt, *, system=None, json_mode=False):
            captured["prompt"] = prompt
            return "ok"

    svc = AskService(tmp_path, chain=ChainClient([CapturingMock()]))
    import sqlite3
    db = sqlite3.connect(str(tmp_path / "synthetic.sqlite"))
    db.row_factory = sqlite3.Row
    tid = db.execute(
        "SELECT id FROM token WHERE surface='言わなかった'").fetchone()["id"]
    db.close()
    svc.ask(AskRequest("synthetic", "token", tid, "Why negative past here?"))
    assert "言わなかった" in captured["prompt"]
    assert "言う" in captured["prompt"]          # lemma in context
    assert "QUESTION: Why negative past here?" in captured["prompt"]


def test_ask_missing_bundle_raises(tmp_path):
    svc = AskService(tmp_path, chain=ChainClient([StaticMock("x")]))
    import pytest
    with pytest.raises(FileNotFoundError):
        svc.ask(AskRequest("nope", "paragraph", 1, "q"))
