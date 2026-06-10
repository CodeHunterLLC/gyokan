#!/usr/bin/env python3
"""End-to-end demo on the synthetic book with the MOCK analysis chain —
the sandbox version of the definition-of-done run. On the host, use
scripts/run_live_analysis.py for the live-Gemini version.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from parallel_reader.llm.chain import ChainClient          # noqa: E402
from parallel_reader.llm.mock import EchoAnalysisMock      # noqa: E402
from parallel_reader.pipeline.runner import PipelineConfig, compile  # noqa: E402

SYN = ROOT / "testdata" / "synthetic"
out = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/syn_e2e.sqlite")
out.unlink(missing_ok=True)

cfg = PipelineConfig(
    jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
    bundle_path=out, tokenizer="fixture", lexicon_path=SYN / "lexicon.json",
    jmdict_path=SYN / "mini_jmdict.xml", embedder="lexicon",
    llm_chain=ChainClient([EchoAnalysisMock()]))
compile(cfg).close()
rc = 0
for ev in ("alignment_eval.py", "analysis_eval.py"):
    print(f"\n--- {ev} ---")
    rc |= subprocess.run([sys.executable, str(ROOT / "evals" / ev),
                          str(out)]).returncode
sys.exit(rc)
