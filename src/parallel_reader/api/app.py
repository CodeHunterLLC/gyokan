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

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from . import services
from .ask import AskRequest, AskService
from ..srs.sync import SrsStore


class TtsRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=8000)
    voice: str = "en-AU-WilliamMultilingualNeural"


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
    def ingest(
        jp: str,
        en: str,
        output: str,
        tokenizer: str | None = None,
        embedder: str | None = None,
        audio: bool | None = None,
        analysis: bool | None = None,
        en_audiobook: str | None = None,
        tts_engine: str | None = None,
        tts_langs: str = "jp,en",
        aligner: str | None = None,
    ):
        try:
            langs = tuple(x.strip() for x in tts_langs.split(",") if x.strip())
            cfg = services.make_ingest_config(
                bundles_path,
                jp=Path(jp),
                en=Path(en),
                output=output,
                tokenizer=tokenizer,
                embedder=embedder,
                audio=audio,
                analysis=analysis,
                en_audiobook=Path(en_audiobook) if en_audiobook else None,
                tts_engine=tts_engine,
                tts_langs=langs,
                aligner=aligner,
            )
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        job = ingest_mgr.submit(cfg)
        return {"job_id": job.id, "bundle_id": cfg.bundle_path.stem,
                "status": job.status}

    @app.post("/ingest/upload")
    async def ingest_upload(
        output: str = Form(...),
        jp: UploadFile = File(...),
        en: UploadFile = File(...),
        en_audiobook: UploadFile | None = File(None),
        tokenizer: str | None = Form(None),
        embedder: str | None = Form(None),
        audio: bool | None = Form(None),
        analysis: bool | None = Form(None),
        tts_engine: str | None = Form(None),
        tts_langs: str = Form("jp,en"),
        aligner: str | None = Form(None),
    ):
        """Upload JP+EN EPUBs (optional EN m4b), compile with audio, serve bundle."""
        try:
            bundle_id = services.safe_bundle_id(output)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        try:
            jp_path = services.save_upload(
                bundles_path, bundle_id, "jp", jp.filename or "jp.epub",
                await jp.read())
            en_path = services.save_upload(
                bundles_path, bundle_id, "en", en.filename or "en.epub",
                await en.read())
            m4b_path = None
            if en_audiobook and en_audiobook.filename:
                m4b_path = services.save_upload(
                    bundles_path, bundle_id, "en_audiobook",
                    en_audiobook.filename, await en_audiobook.read())
            langs = tuple(x.strip() for x in tts_langs.split(",") if x.strip())
            cfg = services.make_ingest_config(
                bundles_path,
                jp=jp_path,
                en=en_path,
                output=bundle_id,
                tokenizer=tokenizer,
                embedder=embedder,
                audio=audio,
                analysis=analysis,
                en_audiobook=m4b_path,
                tts_engine=tts_engine,
                tts_langs=langs,
                aligner=aligner,
            )
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        job = ingest_mgr.submit(cfg)
        return {"job_id": job.id, "bundle_id": bundle_id, "status": job.status}

    @app.get("/ingest/{job_id}")
    def ingest_status(job_id: str):
        job = ingest_mgr.get(job_id)
        if not job:
            raise HTTPException(404, "no such job")
        return {"job_id": job.id, "bundle_id": job.bundle_id,
                "status": job.status, "detail": job.detail,
                "log": job.log[-20:]}

    @app.post("/ask")
    def ask(req: AskRequest):
        try:
            return ask_svc.ask(req)
        except FileNotFoundError as e:
            raise HTTPException(404, str(e))

    @app.post("/tts")
    async def tts(req: TtsRequest):
        """Runtime speech via Edge neural voices — EN, JP, or any Edge locale."""
        from ..audio.edge_tts import synthesize_edge_mp3

        try:
            audio = await synthesize_edge_mp3(req.text, req.voice)
        except Exception as e:
            raise HTTPException(502, f"edge tts failed: {e}") from e
        if not audio:
            return Response(status_code=204)
        return Response(content=audio, media_type="audio/mpeg")

    @app.get("/voices/edge")
    async def edge_voices(locale: str | None = None):
        """List Edge neural voices (locale=ja-JP or en-US to filter)."""
        from ..audio.edge_tts import list_edge_voices

        try:
            return await list_edge_voices(locale)
        except Exception as e:
            raise HTTPException(502, f"edge voice list failed: {e}") from e

    @app.get("/voices/offline")
    def offline_voices():
        """XTTS (EN) + Style-Bert-VITS2 style (JP) options for compile-time audio."""
        from ..audio.voice_catalog import offline_voice_catalog

        return offline_voice_catalog()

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
