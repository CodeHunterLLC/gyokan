#!/usr/bin/env python3
"""HOST SCRIPT — first live Gemini verification (HANDOFF item).

Compiles the synthetic book with the real analysis chain (.env must hold
GEMINI_API_KEY; falls back per SPEC §7), then runs both evals. Expect liberty
recall to be the interesting number — see evals/analysis_eval.py.

  python3 scripts/run_live_analysis.py out/synthetic_live.sqlite
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from parallel_reader.pipeline.runner import PipelineConfig, compile  # noqa: E402

SYN = ROOT / "testdata" / "synthetic"

out = Path(sys.argv[1] if len(sys.argv) > 1 else "out/synthetic_live.sqlite")
cfg = PipelineConfig(
    jp_epub=SYN / "book_jp.epub", en_epub=SYN / "book_en.epub",
    bundle_path=out, tokenizer="fixture", lexicon_path=SYN / "lexicon.json",
    jmdict_path=SYN / "mini_jmdict.xml", embedder="lexicon")
bundle = compile(cfg)
bundle.close()
print("\n--- alignment eval ---")
import subprocess
subprocess.run([sys.executable, str(ROOT / "evals/alignment_eval.py"), str(out)])
print("\n--- analysis eval ---")
subprocess.run([sys.executable, str(ROOT / "evals/analysis_eval.py"), str(out)])
