#!/usr/bin/env python3
"""Build micro EPUBs, compile bundle, print interactive demo URLs.

Full stack (API + PWA reader):
  python scripts/run_micro_demo.py --serve

Then open http://127.0.0.1:8500 — download bundle "micro", tap sentences.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

MICRO = ROOT / "testdata" / "micro"
BUNDLES = ROOT / "bundles"
OUT = BUNDLES / "micro.sqlite"


def _env():
    env = os.environ.copy()
    env["PYTHONPATH"] = "src"
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("HF_HOME", r"D:\hf-cache")
    env.setdefault("HF_HUB_DISABLE_SYMLINKS", "1")
    env["BUNDLES_DIR"] = str(BUNDLES)
    env.setdefault("JMDICT_PATH", str(ROOT / "data" / "JMdict_e.xml"))
    env.setdefault("SBV2_MODEL_DIR", r"D:\gyokan-models\sbv2")
    portfolio_voices = Path(r"D:\personal webapp portfolio\backend\tortoise\voices")
    if portfolio_voices.is_dir():
        env.setdefault("XTTS_VOICES_DIR", str(portfolio_voices))
    env.setdefault("EN_TTS_VOICE", "angie.F")
    env.setdefault("JP_TTS_STYLE", "Neutral")
    pwa_dist = ROOT / "pwa" / "dist"
    if pwa_dist.is_dir():
        env["SERVE_PWA_DIST"] = str(pwa_dist)
    return env


def build_epubs(py: Path) -> None:
    subprocess.run([str(py), "scripts/build_micro_book.py"], cwd=ROOT,
                   check=True, env=_env())


def compile_bundle(py: Path, *, tokenizer: str, embedder: str,
                   audio: bool = False, tts_engine: str = "style-bert-vits2",
                   tts_langs: str = "jp,en", en_audiobook: str | None = None,
                   aligner: str = "whisperx") -> None:
    BUNDLES.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(py), "-m", "parallel_reader", "compile",
        "--jp", str(MICRO / "book_jp.epub"),
        "--en", str(MICRO / "book_en.epub"),
        "-o", str(OUT),
        "--tokenizer", tokenizer,
        "--embedder", embedder,
        "--jmdict", str(ROOT / "data" / "JMdict_e.xml"),
        "--no-analysis",
    ]
    if audio:
        cmd += ["--audio", "--tts-engine", tts_engine,
                "--tts-langs", tts_langs, "--aligner", aligner]
        if en_audiobook:
            cmd += ["--en-audiobook", en_audiobook]
        cmd += ["--en-tts-voice", os.environ.get("EN_TTS_VOICE", "angie.F")]
        cmd += ["--tts-voice", os.environ.get("JP_TTS_STYLE", "Neutral")]
        cmd += ["--force", "stage5_audio", "finalize"]
    subprocess.run(cmd, cwd=ROOT, check=True, env=_env())
    subprocess.run([str(py), "-m", "parallel_reader", "doctor", str(OUT)],
                   cwd=ROOT, check=True, env=_env())


def serve(py: Path, host: str, port: int) -> None:
    env = _env()
    if not (ROOT / "pwa" / "dist").is_dir():
        print("WARN: pwa/dist missing — run: cd pwa && npm run build")
        print("      API still works; use npm run dev for the reader UI.")
    print(f"\nOpen http://{host}:{port}")
    print('  1. Download bundle "micro"')
    print("  2. Tap tokens for lookup, toggle JP/EN/both scripts")
    print("  3. Try /ask on a paragraph (Gemini, cached on repeat)")
    print("  4. Double-tap JP or EN side for TTS (Edge online; offline if compiled)")
    if (ROOT / "bundles" / "micro.audio").is_dir():
        print("  5. Toggle offline/online voices in ☰ menu\n")
    else:
        print("  (no offline audio — recompile with: python scripts/run_micro_demo.py --audio)\n")
    subprocess.run([
        str(py), "-m", "uvicorn", "parallel_reader.api.app:app",
        "--app-dir", "src", "--host", host, "--port", str(port),
    ], cwd=ROOT, env=env)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serve", action="store_true",
                    help="start API (+ built PWA if dist/ exists)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8500)
    ap.add_argument("--tokenizer", default="fugashi", choices=["fugashi", "fixture"])
    ap.add_argument("--embedder", default=None, choices=["lexicon", "labse"])
    ap.add_argument("--audio", action="store_true",
                    help="compile with JP+EN TTS (Style-Bert-VITS2 + XTTS; GPU)")
    ap.add_argument("--tts-engine", default="style-bert-vits2",
                    choices=["stub", "style-bert-vits2", "xtts-v2"],
                    help="JP compile engine (EN uses xtts-v2 unless stub)")
    ap.add_argument("--tts-langs", default="jp,en",
                    help="TTS languages when --audio (default: jp,en)")
    ap.add_argument("--en-audiobook", default=None,
                    help="optional EN m4b/mp3 — WhisperX align instead of EN TTS")
    args = ap.parse_args()
    if args.embedder is None:
        args.embedder = "labse" if args.tokenizer == "fugashi" else "lexicon"
    py = ROOT / ".venv" / "Scripts" / "python.exe"
    if not py.exists():
        py = Path(sys.executable)

    build_epubs(py)
    compile_bundle(py, tokenizer=args.tokenizer, embedder=args.embedder,
                   audio=args.audio, tts_engine=args.tts_engine,
                   tts_langs=args.tts_langs,
                   en_audiobook=args.en_audiobook)
    print(f"bundle ready: {OUT}")
    if args.serve:
        serve(py, args.host, args.port)


if __name__ == "__main__":
    main()
