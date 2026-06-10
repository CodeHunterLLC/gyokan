"""FastAPI app (SPEC §3 decision #1) — thin shell over services.py.

Factory pattern: create_app() builds isolated instances (used by
tests/host/test_api_app.py, which auto-activates once fastapi is installed);
the module-level `app` is for uvicorn:

    uvicorn parallel_reader.api.app:app --host <tailscale-ip> --port 8500

Env: BUNDLES_DIR, SRS_DB, SRS_EXPORT_PATH, JMDICT_PATH,
SERVE_PWA_DIST=/path/to/pwa/dist (optional: serve the built PWA from this
same server so the host doesn't need a second static server).
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from . import services
from .ask import AskRequest, AskService
from ..srs.sync import SrsStore


def create_app(bundles_dir: "Path | None" = None,
               srs_db: "Path | None" = None,
               ask_chain=None) -> FastAPI:
    bundles_path = Path(bundles_dir or os.environ.get("BUNDLES_DIR", "./bundles"))
    app = FastAPI(title="Parallel Reader", version="0.1.0")
    app.add_middleware(   # PWA dev server / phone over Tailscale
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
        allow_headers=["*"])

    ingest_mgr = services.IngestManager()
    ask_svc = AskService(bundles_path, chain=ask_chain)
    srs_store = SrsStore(Path(srs_db or os.environ.get("SRS_DB",
                                                       "./data/srs.sqlite")))

    @app.get("/bundles")
    def bundles():
        return services.list_bundles(bundles_path)

    @app.get("/bundles/{bundle_id}")
    def download(bundle_id: str):
        p = services.bundle_path(bundles_path, bundle_id)
        if not p:
            raise HTTPException(404, "no such bundle")
        return FileResponse(p, media_type="application/vnd.sqlite3",
                            filename=p.name)

    @app.get("/bundles/{bundle_id}/audio")
    def audio_manifest(bundle_id: str):
        m = services.audio_pack_manifest(bundles_path, bundle_id)
        if m is None:
            raise HTTPException(404, "no audio pack for this bundle")
        return m

    @app.get("/bundles/{bundle_id}/audio/{rel:path}")
    def audio_file(bundle_id: str, rel: str):
        p = services.audio_file_path(bundles_path, bundle_id, rel)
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
            bundle_path=bundles_path / f"{output}.sqlite",
            tokenizer=tokenizer, embedder=embedder,
            jmdict_path=Path(os.environ.get("JMDICT_PATH",
                                            "./data/JMdict_e.xml")))
        job = ingest_mgr.submit(cfg)
        return {"job_id": job.id, "status": job.status}

    @app.get("/ingest/{job_id}")
    def ingest_status(job_id: str):
        job = ingest_mgr.get(job_id)
        if not job:
            raise HTTPException(404, "no such job")
        return {"job_id": job.id, "status": job.status,
                "detail": job.detail, "log": job.log[-20:]}

    @app.post("/ask")
    def ask(req: AskRequest):
        try:
            return ask_svc.ask(req)
        except FileNotFoundError as e:
            raise HTTPException(404, str(e))

    @app.post("/srs/sync")
    def srs_sync(payload: dict):
        return srs_store.sync(payload)

    @app.get("/srs/export.apkg")
    def srs_export():
        from ..srs.anki_export import export_apkg
        out = Path(os.environ.get("SRS_EXPORT_PATH", "./data/export.apkg"))
        export_apkg(srs_store.all_cards(), out)
        return FileResponse(out, media_type="application/octet-stream",
                            filename="parallel-reader.apkg")

    pwa_dist = os.environ.get("SERVE_PWA_DIST")
    if pwa_dist and Path(pwa_dist).is_dir():
        from fastapi.staticfiles import StaticFiles
        app.mount("/", StaticFiles(directory=pwa_dist, html=True), name="pwa")

    return app


app = create_app()
