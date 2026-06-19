"""Media-index HTTP service — thin FastAPI shell over MediaIndex.

HOST-RUN (fastapi/uvicorn aren't installable in the dev sandbox; the store
layer is fully tested without it). This is the small local server the apps
point at. Run:

    pip install fastapi 'uvicorn[standard]'
    MEDIA_INDEX_DB=~/.local/share/media-index/media.sqlite \
      uvicorn media_index.app:app --host 127.0.0.1 --port 8700

CORS is open so any of the local apps (different dev ports) can call it.
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .store import MediaIndex


def create_app(db_path: "Path | None" = None) -> FastAPI:
    db = MediaIndex(Path(db_path or os.environ.get(
        "MEDIA_INDEX_DB", "./data/media-index.sqlite")))
    app = FastAPI(title="Shared Media Index", version="0.1.0")
    app.add_middleware(CORSMiddleware, allow_origins=["*"],
                       allow_methods=["*"], allow_headers=["*"])

    @app.get("/health")
    def health():
        return {"ok": True, "stats": db.stats()}

    @app.get("/media")
    def list_media(kind: str = None, q: str = None, origin: str = None,
                   has_audio: bool = None):
        return db.list(kind=kind, q=q, origin=origin, has_audio=has_audio)

    @app.get("/media/{item_id}")
    def get_media(item_id: str):
        item = db.get(item_id)
        if not item:
            raise HTTPException(404, "no such media item")
        return item

    @app.post("/media")
    def register_media(item: dict):
        try:
            return db.register(item)
        except ValueError as e:
            raise HTTPException(422, str(e))

    @app.delete("/media/{item_id}")
    def delete_media(item_id: str):
        if not db.delete(item_id):
            raise HTTPException(404, "no such media item")
        return {"deleted": item_id}

    return app


app = create_app()
