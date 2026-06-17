"""Framework-free service layer behind the FastAPI app (testable without
fastapi installed — see HANDOFF.md environment notes).
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import traceback
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple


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
            audio_d = audio_pack_dir(d, f.stem)
            audio_bytes = 0
            if audio_d:
                audio_bytes = sum(
                    p.stat().st_size for p in audio_d.rglob("*") if p.is_file())
            counts = manifest.get("counts", {})
            out.append({
                "id": f.stem,
                "filename": f.name,
                "title_jp": book["title_jp"] if book else None,
                "title_en": book["title_en"] if book else None,
                "size_bytes": f.stat().st_size,
                "counts": counts,
                "pipeline_version": manifest.get("pipeline_version"),
                "has_audio": audio_d is not None,
                "audio_size_bytes": audio_bytes,
                "audio_segments": counts.get("audio_segment", 0),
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
    bundle_id: str = ""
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
            job.bundle_id = cfg.bundle_path.stem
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


_BUNDLE_ID_RE = re.compile(r"^[\w][\w\-.]{0,63}$")


def safe_bundle_id(output: str) -> str:
    """Filesystem-safe bundle id from user-provided slug/title."""
    s = re.sub(r"[^\w\-.]+", "-", (output or "").strip()).strip("-")
    if not s or not _BUNDLE_ID_RE.match(s):
        raise ValueError(f"invalid bundle id {output!r}")
    return s


def ingest_defaults() -> dict:
    """Env-driven defaults for /ingest and /ingest/upload (audio on by default)."""
    audio = os.environ.get("INGEST_AUDIO", "true").lower() in ("1", "true", "yes")
    analysis = os.environ.get("INGEST_ANALYSIS", "true").lower() in ("1", "true", "yes")
    tts_langs = tuple(
        x.strip() for x in os.environ.get("INGEST_TTS_LANGS", "jp,en").split(",")
        if x.strip())
    return {
        "audio": audio,
        "analysis": analysis,
        "tts_engine": os.environ.get(
            "INGEST_TTS_ENGINE", "style-bert-vits2" if audio else "stub"),
        "en_tts_engine": os.environ.get("EN_TTS_ENGINE", "xtts-v2"),
        "en_tts_voice": os.environ.get("EN_TTS_VOICE", "william.M"),
        "tts_langs": tts_langs,
        "aligner": os.environ.get("INGEST_ALIGNER", "whisperx"),
        "tokenizer": os.environ.get("INGEST_TOKENIZER", "fugashi"),
        "embedder": os.environ.get("INGEST_EMBEDDER", "labse"),
    }


def make_ingest_config(
    bundles_dir: "Path | str",
    *,
    jp: Path,
    en: Path,
    output: str,
    tokenizer: Optional[str] = None,
    embedder: Optional[str] = None,
    lexicon_path: Optional[Path] = None,
    jmdict_path: Optional[Path] = None,
    audio: Optional[bool] = None,
    analysis: Optional[bool] = None,
    en_audiobook: Optional[Path] = None,
    tts_engine: Optional[str] = None,
    en_tts_engine: Optional[str] = None,
    en_tts_voice: Optional[str] = None,
    tts_langs: Optional[Tuple[str, ...]] = None,
    aligner: Optional[str] = None,
):
    """Build PipelineConfig for ingest jobs; audio enabled unless overridden."""
    from ..pipeline.runner import PipelineConfig

    defaults = ingest_defaults()
    bundle_id = safe_bundle_id(output)
    use_audio = defaults["audio"] if audio is None else audio
    use_analysis = defaults["analysis"] if analysis is None else analysis
    langs = defaults["tts_langs"] if tts_langs is None else tts_langs
    engine = tts_engine or (defaults["tts_engine"] if use_audio else "stub")
    en_engine = en_tts_engine or (
        defaults["en_tts_engine"] if use_audio and engine != "stub" else "stub")
    en_voice = en_tts_voice or defaults["en_tts_voice"]
    align = aligner or (
        defaults["aligner"] if en_audiobook else ("stub" if not use_audio else "stub"))
    if en_audiobook and align == "stub":
        align = defaults["aligner"]
    return PipelineConfig(
        jp_epub=Path(jp),
        en_epub=Path(en),
        bundle_path=Path(bundles_dir) / f"{bundle_id}.sqlite",
        tokenizer=tokenizer or defaults["tokenizer"],
        embedder=embedder or defaults["embedder"],
        lexicon_path=lexicon_path or (
            Path(os.environ["LEXICON_PATH"])
            if os.environ.get("LEXICON_PATH") else None),
        jmdict_path=Path(jmdict_path or os.environ.get(
            "JMDICT_PATH", "./data/JMdict_e.xml")),
        analysis=use_analysis,
        audio=use_audio,
        en_audiobook=Path(en_audiobook) if en_audiobook else None,
        aligner=align,
        tts_engine=engine,
        en_tts_engine=en_engine,
        en_tts_voice=en_voice,
        tts_langs=langs,
        force_stages=["stage5_audio"] if use_audio else [],
    )


def upload_dir(bundles_dir: "Path | str", bundle_id: str) -> Path:
    d = Path(bundles_dir) / "uploads" / bundle_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_upload(bundles_dir: "Path | str", bundle_id: str,
                field: str, filename: str, data: bytes) -> Path:
    """Persist one uploaded file under bundles/uploads/{bundle_id}/."""
    ext = Path(filename or "").suffix.lower()
    if field in ("jp", "en") and ext not in (".epub",):
        ext = ".epub"
    if field == "en_audiobook" and ext not in (".m4b", ".m4a", ".mp3", ".mp4"):
        ext = ext or ".m4b"
    dest = upload_dir(bundles_dir, bundle_id) / f"{field}{ext}"
    dest.write_bytes(data)
    return dest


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
