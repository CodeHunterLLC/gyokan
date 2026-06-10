"""FastAPI app (SPEC §3 decision #1) — thin shell over services.py.

HOST VERIFICATION REQUIRED: fastapi/uvicorn are not installable in the dev
sandbox; this module is written-not-run. Run:
    pip install fastapi 'uvicorn[standard]' python-dotenv
    uvicorn parallel_reader.api.app:app --host 0.0.0.0 --port 8500
then check /bundles from a Tailscale peer. See HANDOFF.md.
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from . import services
from .ask import AskService, AskRequest
from ..srs.sync import SrsStore

BUNDLES_DIR = Path(os.environ.get("BUNDLES_DIR", "./bundles"))

app = FastAPI(title="Parallel Reader", version="0.1.0")
app.add_middleware(   # PWA dev server / phone over Tailscale
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_ingest = services.IngestManager()
_ask = AskService(BUNDLES_DIR)
_srs = SrsStore(Path(os.environ.get("SRS_DB", "./data/srs.sqlite")))


@app.get("/bundles")
def bundles():
    return services.list_bundles(BUNDLES_DIR)


@app.get("/bundles/{bundle_id}")
def download(bundle_id: str):
    p = services.bundle_path(BUNDLES_DIR, bundle_id)
    if not p:
        raise HTTPException(404, "no such bundle")
    return FileResponse(p, media_type="application/vnd.sqlite3",
                        filename=p.name)


@app.get("/bundles/{bundle_id}/audio")
def audio_manifest(bundle_id: str):
    m = services.audio_pack_manifest(BUNDLES_DIR, bundle_id)
    if m is None:
        raise HTTPException(404, "no audio pack for this bundle")
    return m


@app.get("/bundles/{bundle_id}/audio/{rel:path}")
def audio_file(bundle_id: str, rel: str):
    p = services.audio_file_path(BUNDLES_DIR, bundle_id, rel)
    if not p:
        raise HTTPException(404, "no such audio file")
    media = "audio/mp4" if p.suffix == ".m4a" else "audio/wav"
    return FileResponse(p, media_type=media)


@app.post("/ingest")
def ingest(jp: str, en: str, output: str, tokenizer: str = "fugashi",
           embedder: str = "labse"):
    from ..pipeline.runner import PipelineConfig
    cfg = PipelineConfig(
        jp_epub=Path(jp), en_epub=Path(en),
        bundle_path=BUNDLES_DIR / f"{output}.sqlite",
        tokenizer=tokenizer, embedder=embedder,
        jmdict_path=Path(os.environ.get("JMDICT_PATH", "./data/JMdict_e.xml")))
    job = _ingest.submit(cfg)
    return {"job_id": job.id, "status": job.status}


@app.get("/ingest/{job_id}")
def ingest_status(job_id: str):
    job = _ingest.get(job_id)
    if not job:
        raise HTTPException(404, "no such job")
    return {"job_id": job.id, "status": job.status,
            "detail": job.detail, "log": job.log[-20:]}


@app.post("/ask")
def ask(req: AskRequest):
    return _ask.ask(req)


@app.post("/srs/sync")
def srs_sync(payload: dict):
    return _srs.sync(payload)


@app.get("/srs/export.apkg")
def srs_export():
    from ..srs.anki_export import export_apkg
    out = Path(os.environ.get("SRS_EXPORT_PATH", "./data/export.apkg"))
    export_apkg(_srs.all_cards(), out)
    return FileResponse(out, media_type="application/octet-stream",
                        filename="parallel-reader.apkg")
