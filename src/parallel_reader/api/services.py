"""Framework-free service layer behind the FastAPI app (testable without
fastapi installed — see HANDOFF.md environment notes).
"""
from __future__ import annotations

import json
import sqlite3
import threading
import traceback
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


def list_bundles(bundles_dir: "Path | str") -> List[dict]:
    """Bundle catalog for /bundles: id (filename stem), titles, counts, size."""
    out = []
    d = Path(bundles_dir)
    if not d.exists():
        return out
    for f in sorted(d.glob("*.sqlite")):
        try:
            db = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
            db.row_factory = sqlite3.Row
            book = db.execute(
                "SELECT title_jp, title_en, manifest_json FROM book LIMIT 1"
            ).fetchone()
            manifest = json.loads(book["manifest_json"]) if book and book["manifest_json"] else {}
            db.close()
            out.append({
                "id": f.stem,
                "filename": f.name,
                "title_jp": book["title_jp"] if book else None,
                "title_en": book["title_en"] if book else None,
                "size_bytes": f.stat().st_size,
                "counts": manifest.get("counts", {}),
                "pipeline_version": manifest.get("pipeline_version"),
            })
        except sqlite3.Error:
            continue   # unreadable/partial bundle: skip, don't 500 the catalog
    return out


def bundle_path(bundles_dir: "Path | str", bundle_id: str) -> Optional[Path]:
    """Resolve a bundle id to a file, refusing path traversal."""
    if "/" in bundle_id or "\\" in bundle_id or ".." in bundle_id:
        return None
    p = Path(bundles_dir) / f"{bundle_id}.sqlite"
    return p if p.exists() else None


@dataclass
class IngestJob:
    id: str
    status: str = "queued"        # queued | running | done | failed
    detail: str = ""
    log: List[str] = field(default_factory=list)


class IngestManager:
    """Queue/track compilations for /ingest (single worker — home server)."""

    def __init__(self):
        self._jobs: Dict[str, IngestJob] = {}
        self._lock = threading.Lock()

    def submit(self, cfg, runner=None) -> IngestJob:
        from ..pipeline.runner import compile as default_runner
        run = runner or default_runner
        job = IngestJob(id=uuid.uuid4().hex[:12])
        with self._lock:
            self._jobs[job.id] = job

        def work():
            job.status = "running"
            try:
                bundle = run(cfg, log=job.log.append)
                bundle.close()
                job.status = "done"
                job.detail = str(cfg.bundle_path)
            except Exception as e:
                job.status = "failed"
                job.detail = repr(e)
                job.log.append(traceback.format_exc())

        threading.Thread(target=work, daemon=True).start()
        return job

    def get(self, job_id: str) -> Optional[IngestJob]:
        with self._lock:
            return self._jobs.get(job_id)


def audio_pack_dir(bundles_dir: "Path | str", bundle_id: str) -> Optional[Path]:
    if "/" in bundle_id or "\\" in bundle_id or ".." in bundle_id:
        return None
    d = Path(bundles_dir) / f"{bundle_id}.audio"
    return d if d.is_dir() else None


def audio_pack_manifest(bundles_dir: "Path | str", bundle_id: str) -> Optional[List[dict]]:
    """Relative files + sizes for the PWA's audio-pack download (SPEC §4:
    audio pack is a separate, optional download)."""
    d = audio_pack_dir(bundles_dir, bundle_id)
    if d is None:
        return None
    return [{"path": str(f.relative_to(d)).replace("\\", "/"),
             "size_bytes": f.stat().st_size}
            for f in sorted(d.rglob("*")) if f.is_file()]


def audio_file_path(bundles_dir: "Path | str", bundle_id: str,
                    rel: str) -> Optional[Path]:
    d = audio_pack_dir(bundles_dir, bundle_id)
    if d is None:
        return None
    p = (d / rel).resolve()
    if not str(p).startswith(str(d.resolve())) or not p.is_file():
        return None   # traversal or missing
    return p
