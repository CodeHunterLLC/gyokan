"""MediaIndex — SQLite-backed catalog of shared media items (pure stdlib).

One row per logical item (an EPUB, a JP/EN EPUB pair, an audiobook, a clip
collection, a compiled bundle, or an asset image). Source files stay where they
are on disk; the index only records pointers + metadata, so adopting it never
moves or duplicates anyone's files.

Mirrors the SrsStore pattern (framework-free, fully testable without a server).
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import List, Optional

KINDS = {
    "epub", "epub_pair", "audiobook", "audio_clips", "bundle",
    "image_background", "image_character", "other",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS media_item (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  title_jp TEXT,
  title_en TEXT,
  series TEXT,
  volume TEXT,
  cover_ref TEXT,
  source_paths_json TEXT NOT NULL DEFAULT '{}',  -- {role: path}, e.g. jp_epub/en_epub/audiobook
  has_audio INTEGER NOT NULL DEFAULT 0,
  langs_json TEXT NOT NULL DEFAULT '[]',
  origin_app TEXT,                                -- parallel-reader | audiobook-gen | av-reader
  checksum TEXT,                                  -- optional, for dedupe
  meta_json TEXT NOT NULL DEFAULT '{}',
  deleted INTEGER NOT NULL DEFAULT 0,
  added_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_media_kind ON media_item(kind, deleted);
CREATE INDEX IF NOT EXISTS idx_media_checksum ON media_item(checksum);
"""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class MediaIndex:
    def __init__(self, path: "Path | str"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    @staticmethod
    def _to_item(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "kind": row["kind"],
            "title_jp": row["title_jp"],
            "title_en": row["title_en"],
            "series": row["series"],
            "volume": row["volume"],
            "cover_ref": row["cover_ref"],
            "source_paths": json.loads(row["source_paths_json"] or "{}"),
            "has_audio": bool(row["has_audio"]),
            "langs": json.loads(row["langs_json"] or "[]"),
            "origin_app": row["origin_app"],
            "checksum": row["checksum"],
            "meta": json.loads(row["meta_json"] or "{}"),
            "deleted": bool(row["deleted"]),
            "added_at": row["added_at"],
            "updated_at": row["updated_at"],
        }

    def register(self, item: dict) -> dict:
        """Upsert one item by id (id required, app-provided stable slug/hash).
        added_at is preserved across updates; updated_at is bumped."""
        if not item.get("id"):
            raise ValueError("media item requires an 'id'")
        kind = item.get("kind", "other")
        if kind not in KINDS:
            raise ValueError(f"unknown kind {kind!r}; allowed: {sorted(KINDS)}")
        now = _now()
        with self.db:
            self.db.execute(
                "INSERT INTO media_item(id,kind,title_jp,title_en,series,volume,"
                "cover_ref,source_paths_json,has_audio,langs_json,origin_app,"
                "checksum,meta_json,deleted,added_at,updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,0,?,?) "
                "ON CONFLICT(id) DO UPDATE SET kind=excluded.kind,"
                "title_jp=excluded.title_jp,title_en=excluded.title_en,"
                "series=excluded.series,volume=excluded.volume,"
                "cover_ref=excluded.cover_ref,"
                "source_paths_json=excluded.source_paths_json,"
                "has_audio=excluded.has_audio,langs_json=excluded.langs_json,"
                "origin_app=excluded.origin_app,checksum=excluded.checksum,"
                "meta_json=excluded.meta_json,deleted=0,"
                "updated_at=excluded.updated_at",
                (item["id"], kind, item.get("title_jp"), item.get("title_en"),
                 item.get("series"), item.get("volume"), item.get("cover_ref"),
                 json.dumps(item.get("source_paths", {}), ensure_ascii=False),
                 1 if item.get("has_audio") else 0,
                 json.dumps(item.get("langs", []), ensure_ascii=False),
                 item.get("origin_app"), item.get("checksum"),
                 json.dumps(item.get("meta", {}), ensure_ascii=False),
                 now, now))
        return self.get(item["id"], include_deleted=True)

    def get(self, item_id: str, include_deleted: bool = False) -> Optional[dict]:
        row = self.db.execute(
            "SELECT * FROM media_item WHERE id=?", (item_id,)).fetchone()
        if not row:
            return None
        item = self._to_item(row)
        if item["deleted"] and not include_deleted:
            return None
        return item

    def list(self, kind: Optional[str] = None, q: Optional[str] = None,
             origin: Optional[str] = None, has_audio: Optional[bool] = None,
             include_deleted: bool = False) -> List[dict]:
        sql = "SELECT * FROM media_item WHERE 1=1"
        params: list = []
        if not include_deleted:
            sql += " AND deleted=0"
        if kind:
            sql += " AND kind=?"
            params.append(kind)
        if origin:
            sql += " AND origin_app=?"
            params.append(origin)
        if has_audio is not None:
            sql += " AND has_audio=?"
            params.append(1 if has_audio else 0)
        sql += " ORDER BY updated_at DESC, id"
        rows = [self._to_item(r) for r in self.db.execute(sql, params)]
        if q:
            ql = q.lower()
            rows = [r for r in rows if ql in " ".join(filter(None, [
                r["title_jp"] or "", r["title_en"] or "",
                r["series"] or "", r["id"]])).lower()]
        return rows

    def find_by_checksum(self, checksum: str) -> List[dict]:
        if not checksum:
            return []
        return [self._to_item(r) for r in self.db.execute(
            "SELECT * FROM media_item WHERE checksum=? AND deleted=0",
            (checksum,))]

    def delete(self, item_id: str) -> bool:
        with self.db:
            cur = self.db.execute(
                "UPDATE media_item SET deleted=1, updated_at=? WHERE id=?",
                (_now(), item_id))
        return cur.rowcount > 0

    def stats(self) -> dict:
        by_kind = {r["kind"]: r["n"] for r in self.db.execute(
            "SELECT kind, COUNT(*) n FROM media_item WHERE deleted=0 GROUP BY kind")}
        total = sum(by_kind.values())
        return {"total": total, "by_kind": by_kind}

    def close(self):
        self.db.close()
