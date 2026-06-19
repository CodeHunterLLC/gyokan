"""Tiny CLI to inspect/seed the shared media index (stdlib only, runs anywhere).

    python -m media_index.cli stats   path/to/media.sqlite
    python -m media_index.cli list    path/to/media.sqlite [--kind epub_pair]
    python -m media_index.cli register path/to/media.sqlite item.json
"""
from __future__ import annotations

import argparse
import json
import sys

from .store import MediaIndex


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="media_index")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stats"); s.add_argument("db")
    l = sub.add_parser("list"); l.add_argument("db"); l.add_argument("--kind")
    l.add_argument("--origin")
    r = sub.add_parser("register"); r.add_argument("db"); r.add_argument("json_file")
    args = p.parse_args(argv)
    mi = MediaIndex(args.db)
    if args.cmd == "stats":
        print(json.dumps(mi.stats(), indent=2, ensure_ascii=False))
    elif args.cmd == "list":
        print(json.dumps(mi.list(kind=args.kind, origin=args.origin),
                         indent=2, ensure_ascii=False))
    elif args.cmd == "register":
        item = json.loads(open(args.json_file, encoding="utf-8").read())
        print(json.dumps(mi.register(item), indent=2, ensure_ascii=False))
    mi.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
