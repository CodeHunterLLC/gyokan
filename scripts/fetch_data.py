#!/usr/bin/env python3
"""HOST script: fetch the real JMdict snapshot + UniDic dictionary.

  python3 scripts/fetch_data.py [--dest data/]

- JMdict_e (~60 MB gz): http://ftp.edrdg.org/pub/Nihongo/JMdict_e.gz
  (EDRDG licence: CC BY-SA 4.0 — personal use fine, keep attribution)
- UniDic (~1 GB): installed via `python -m unidic download` (pip package)
Verifies the JMdict loader parses the download and reports entry count.
"""
import argparse
import gzip
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

JMDICT_URL = "http://ftp.edrdg.org/pub/Nihongo/JMdict_e.gz"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default=str(ROOT / "data"))
    ap.add_argument("--skip-unidic", action="store_true")
    args = ap.parse_args()
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)

    out = dest / "JMdict_e.xml"
    if out.exists():
        print(f"already present: {out}")
    else:
        gz = dest / "JMdict_e.gz"
        print(f"downloading {JMDICT_URL} …")
        urllib.request.urlretrieve(JMDICT_URL, gz)
        print("decompressing …")
        with gzip.open(gz, "rb") as fin, open(out, "wb") as fout:
            shutil.copyfileobj(fin, fout)
        gz.unlink()
    print("verifying loader parses it (takes ~a minute) …")
    from parallel_reader.jmdict import load_jmdict
    jm = load_jmdict(out)
    print(f"OK: {len(jm.entries)} JMdict entries")
    assert len(jm.entries) > 150_000, "suspiciously small JMdict"
    print(f"set JMDICT_PATH={out} in .env")

    if not args.skip_unidic:
        try:
            import unidic  # noqa: F401
            print("installing UniDic data (~1 GB) …")
            subprocess.run([sys.executable, "-m", "unidic", "download"],
                           check=True)
        except ImportError:
            print("unidic not installed — run: pip install fugashi unidic "
                  "&& python -m unidic download")


if __name__ == "__main__":
    main()
