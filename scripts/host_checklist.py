#!/usr/bin/env python3
"""Host-machine doctor: walks the HANDOFF checklist, prints what's missing and
the EXACT next command. Run it repeatedly until all green:

    python3 scripts/host_checklist.py
"""
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

GREEN, RED, YELLOW, END = "\033[92m", "\033[91m", "\033[93m", "\033[0m"
results = []


def check(name, ok, fix="", warn=False):
    mark = (f"{GREEN}✓{END}" if ok else
            f"{YELLOW}~{END}" if warn else f"{RED}✗{END}")
    print(f" {mark} {name}")
    if not ok and fix:
        print(f"     → {fix}")
    results.append((name, ok, warn))


def has_module(name):
    return importlib.util.find_spec(name) is not None


def main():
    print("== Parallel Reader host checklist ==\n")

    print("[1] Environment")
    v = sys.version_info
    check(f"Python {v.major}.{v.minor}", (v.major, v.minor) >= (3, 11),
          "install Python 3.11+ (code is 3.10-compatible, spec wants 3.11+)",
          warn=(v.major, v.minor) == (3, 10))
    check("running from a real git clone",
          (ROOT / ".git").is_dir(),
          "git clone repo.git.bundle parallel-reader  # don't work on the raw folder")
    check("ffmpeg", shutil.which("ffmpeg") is not None, "apt/scoop install ffmpeg")
    check("node + npm", shutil.which("npm") is not None, "install Node 20+")

    print("\n[2] Python deps (core)")
    for mod, pipname in [("pytest", "pytest"), ("fastapi", "fastapi"),
                         ("uvicorn", "uvicorn[standard]"),
                         ("requests", "requests"),
                         ("dotenv", "python-dotenv"), ("yaml", "pyyaml"),
                         ("lxml", "lxml"), ("bs4", "beautifulsoup4"),
                         ("numpy", "numpy")]:
        check(mod, has_module(mod), f"pip install '{pipname}'")

    print("\n[3] Secrets")
    env = ROOT / ".env"
    check(".env exists", env.exists(), "cp .env.example .env  # then fill keys")
    if env.exists():
        content = env.read_text(encoding="utf-8")
        for key in ("GEMINI_API_KEY", "OPENROUTER_API_KEY"):
            filled = any(line.startswith(key + "=") and len(line.split("=", 1)[1].strip()) > 8
                         for line in content.splitlines())
            check(f"{key} filled", filled, f"add {key} to .env", warn=True)

    print("\n[4] Test suite")
    if has_module("pytest"):
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--co", "-x"],
                           cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        check("pytest collects", r.returncode == 0,
              "pytest -q --co  # read the error")
        print("     → now run: pytest  (host-only tests in tests/host/ "
              "activate as deps appear)")
    else:
        check("pytest collects", False, "pip install pytest")

    print("\n[5] Heavy deps (host work items)")
    check("fugashi + UniDic", has_module("fugashi"),
          "pip install fugashi unidic && python -m unidic download", warn=True)
    check("sentence-transformers (LaBSE)", has_module("sentence_transformers"),
          "pip install sentence-transformers  # ~1.8GB model on first use",
          warn=True)
    check("genanki", has_module("genanki"), "pip install genanki", warn=True)
    check("py-fsrs (sanity ref)", has_module("fsrs"), "pip install fsrs",
          warn=True)
    jmdict = Path(os.environ.get("JMDICT_PATH", ROOT / "data" / "JMdict_e.xml"))
    check("JMdict snapshot", jmdict.exists(),
          "python3 scripts/fetch_data.py  # downloads JMdict_e", warn=True)

    print("\n[6] Services")
    try:
        import requests as rq
        ok = rq.get(os.environ.get("OLLAMA_BASE_URL",
                                   "http://localhost:11434") + "/api/tags",
                    timeout=2).status_code == 200
    except Exception:
        ok = False
    check("Ollama reachable", ok, "start Ollama; ollama pull qwen3:32b",
          warn=True)
    check("tailscale", shutil.which("tailscale") is not None,
          "install Tailscale for phone access", warn=True)

    print("\n[7] PWA")
    check("pwa/node_modules", (ROOT / "pwa" / "node_modules").is_dir(),
          "cd pwa && npm install")
    check("pwa/dist build", (ROOT / "pwa" / "dist" / "index.html").exists(),
          "cd pwa && npm test && npm run build")

    print("\n[8] Live verifications (run once deps above are green)")
    print("     → python3 scripts/run_mock_e2e.py        # offline e2e")
    print("     → python3 scripts/run_live_analysis.py   # live Gemini + evals")
    print("     → python3 scripts/generate_synthetic_book.py --theme ... --out ...")
    print("     → uvicorn parallel_reader.api.app:app --app-dir src "
          "--host <ts-ip> --port 8500")

    hard_fails = [n for n, ok, warn in results if not ok and not warn]
    print(f"\n{'ALL GREEN' if not hard_fails else 'BLOCKING: ' + ', '.join(hard_fails)}")
    return 1 if hard_fails else 0


if __name__ == "__main__":
    sys.exit(main())
