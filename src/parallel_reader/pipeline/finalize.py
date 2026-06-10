"""Stage 6 — bundle finalization (SPEC §4): manifest + integrity checksums."""
from __future__ import annotations

import hashlib
import json
import time


def _table_checksum(db, table: str, cols: str) -> str:
    h = hashlib.sha256()
    for row in db.execute(f"SELECT {cols} FROM {table} ORDER BY 1"):
        h.update(repr(tuple(row)).encode())
    return h.hexdigest()[:16]


def run(bundle, cfg) -> str:
    from .runner import PIPELINE_VERSION
    db = bundle.db
    counts = {t: db.execute(f"SELECT COUNT(*) c FROM {t}").fetchone()["c"]
              for t in ("chapter", "paragraph", "token", "alignment",
                        "jmdict_entry", "analysis", "audio_segment")}
    manifest = {
        "pipeline_version": PIPELINE_VERSION,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tokenizer": cfg.tokenizer,
        "embedder": cfg.embedder,
        "counts": counts,
        "checksums": {
            "paragraph": _table_checksum(db, "paragraph", "id,chapter_id,idx,lang,text"),
            "token": _table_checksum(db, "token", "id,paragraph_id,idx,surface"),
            "alignment": _table_checksum(
                db, "alignment",
                "id,jp_paragraph_id,en_paragraph_id,relation,group_id"),
        },
        "stages": {r["name"]: r["status"] for r in
                   db.execute("SELECT name,status FROM pipeline_stage")},
    }
    bundle.write_manifest(manifest)
    return f"manifest written ({sum(counts.values())} rows)"
