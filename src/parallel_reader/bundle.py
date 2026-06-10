"""SQLite book bundle (SPEC §5) — one file per book, the product itself.

Adds two bookkeeping tables beyond the spec schema (see docs/decisions.md):
- pipeline_stage: stage status for idempotent, resumable compilation (SPEC §4)
- ruby_annotation: Stage 1 furigana ground truth consumed by Stage 2
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Optional

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS book (
  id INTEGER PRIMARY KEY,
  title_jp TEXT, title_en TEXT, series TEXT, volume TEXT,
  manifest_json TEXT
);
CREATE TABLE IF NOT EXISTS chapter (
  id INTEGER PRIMARY KEY,
  book_id INTEGER NOT NULL REFERENCES book(id),
  idx INTEGER NOT NULL,
  title_jp TEXT, title_en TEXT
);
CREATE TABLE IF NOT EXISTS paragraph (
  id INTEGER PRIMARY KEY,
  chapter_id INTEGER NOT NULL REFERENCES chapter(id),
  idx INTEGER NOT NULL,                -- order within chapter, per language
  lang TEXT NOT NULL CHECK (lang IN ('jp','en')),
  text TEXT NOT NULL,
  html_original TEXT
);
CREATE TABLE IF NOT EXISTS alignment (
  id INTEGER PRIMARY KEY,
  jp_paragraph_id INTEGER REFERENCES paragraph(id),
  en_paragraph_id INTEGER REFERENCES paragraph(id),
  confidence REAL NOT NULL,
  relation TEXT NOT NULL CHECK (relation IN ('1to1','merge','split','jp_only','en_only')),
  group_id INTEGER NOT NULL            -- rows of one N↔M unit share a group_id
);
CREATE TABLE IF NOT EXISTS analysis (
  alignment_group_id INTEGER PRIMARY KEY,   -- references alignment.group_id
  translation_notes_json TEXT,
  grammar_highlights_json TEXT,
  nuance_flags_json TEXT,
  analysis_source TEXT
);
CREATE TABLE IF NOT EXISTS token (
  id INTEGER PRIMARY KEY,
  paragraph_id INTEGER NOT NULL REFERENCES paragraph(id),
  idx INTEGER NOT NULL,
  surface TEXT NOT NULL,
  lemma TEXT,
  reading_kana TEXT,
  pos TEXT,
  conj_type TEXT,
  conj_form TEXT,
  char_start INTEGER NOT NULL,
  char_end INTEGER NOT NULL,
  jmdict_id INTEGER
);
CREATE TABLE IF NOT EXISTS jmdict_entry (
  jmdict_id INTEGER PRIMARY KEY,
  kanji TEXT,
  reading TEXT NOT NULL,
  pos TEXT,
  glosses_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audio_segment (
  id INTEGER PRIMARY KEY,
  paragraph_id INTEGER NOT NULL REFERENCES paragraph(id),
  lang TEXT NOT NULL,
  source TEXT NOT NULL CHECK (source IN ('m4b','tts')),
  file_ref TEXT NOT NULL,
  start_ms INTEGER NOT NULL,
  end_ms INTEGER NOT NULL,
  tts_voice TEXT,
  words_json TEXT                          -- [[word,start_ms,end_ms],...] for karaoke
);
CREATE TABLE IF NOT EXISTS ask_cache (
  id INTEGER PRIMARY KEY,
  scope_type TEXT NOT NULL,
  scope_id INTEGER NOT NULL,
  question_hash TEXT NOT NULL,
  question TEXT NOT NULL,
  answer TEXT NOT NULL,
  model TEXT,
  created_at TEXT NOT NULL,
  UNIQUE (scope_type, scope_id, question_hash)
);
CREATE TABLE IF NOT EXISTS ruby_annotation (
  id INTEGER PRIMARY KEY,
  paragraph_id INTEGER NOT NULL REFERENCES paragraph(id),
  base TEXT NOT NULL,
  reading TEXT NOT NULL,
  char_start INTEGER NOT NULL,
  char_end INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS pipeline_stage (
  name TEXT PRIMARY KEY,
  status TEXT NOT NULL CHECK (status IN ('pending','running','done','failed')),
  detail TEXT,
  updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_paragraph_chapter ON paragraph(chapter_id, lang, idx);
CREATE INDEX IF NOT EXISTS idx_token_paragraph ON token(paragraph_id, idx);
CREATE INDEX IF NOT EXISTS idx_alignment_jp ON alignment(jp_paragraph_id);
CREATE INDEX IF NOT EXISTS idx_alignment_en ON alignment(en_paragraph_id);
CREATE INDEX IF NOT EXISTS idx_alignment_group ON alignment(group_id);
"""


class Bundle:
    def __init__(self, path: "Path | str"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path))
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)
        self.db.execute(
            f"PRAGMA user_version = {SCHEMA_VERSION}")
        self.db.commit()

    # --- stage bookkeeping (idempotency / resume) ---
    def stage_status(self, name: str) -> Optional[str]:
        row = self.db.execute(
            "SELECT status FROM pipeline_stage WHERE name=?", (name,)).fetchone()
        return row["status"] if row else None

    def set_stage(self, name: str, status: str, detail: str = ""):
        self.db.execute(
            "INSERT INTO pipeline_stage(name,status,detail,updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(name) DO UPDATE SET status=excluded.status, "
            "detail=excluded.detail, updated_at=excluded.updated_at",
            (name, status, detail, time.time()))
        self.db.commit()

    # --- manifest ---
    def write_manifest(self, manifest: dict):
        self.db.execute("UPDATE book SET manifest_json=? WHERE id=1",
                        (json.dumps(manifest, ensure_ascii=False),))
        self.db.commit()

    def manifest(self) -> Optional[dict]:
        row = self.db.execute("SELECT manifest_json FROM book WHERE id=1").fetchone()
        return json.loads(row["manifest_json"]) if row and row["manifest_json"] else None

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
