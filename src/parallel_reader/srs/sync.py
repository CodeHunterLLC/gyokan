"""/srs/sync server store (SPEC §5): server holds the canonical copy;
last-write-wins per card (single-user v1). Fully implemented + tested.

Payload (client → server):
  {"device_id": str,
   "cards": [{"id": str, "book_id": str, "token_ref": int|null,
              "paragraph_ref": int|null, "front_config": {...},
              "fields": {...}, "fsrs_state": {...}, "due": iso,
              "deleted": bool, "updated_at": iso}],
   "review_logs": [{"id": str, "card_id": str, "reviewed_at": iso,
                    "rating": 1-4, "fsrs_snapshot": {...}}]}
Response: {"cards": [...all canonical cards...], "applied": n, "ignored": n}
Review logs are append-only (idempotent on id).
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS card (
  id TEXT PRIMARY KEY,
  book_id TEXT,
  token_ref INTEGER,
  paragraph_ref INTEGER,
  front_config TEXT NOT NULL,
  fields TEXT NOT NULL,
  fsrs_state TEXT NOT NULL,
  due TEXT,
  deleted INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL,
  device_id TEXT
);
CREATE TABLE IF NOT EXISTS review_log (
  id TEXT PRIMARY KEY,
  card_id TEXT NOT NULL,
  reviewed_at TEXT NOT NULL,
  rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 4),
  fsrs_snapshot TEXT NOT NULL,
  device_id TEXT
);
"""


class SrsStore:
    def __init__(self, path: "Path | str"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    def sync(self, payload: dict) -> dict:
        device = payload.get("device_id", "unknown")
        applied = ignored = 0
        with self.db:
            for c in payload.get("cards", []):
                row = self.db.execute(
                    "SELECT updated_at FROM card WHERE id=?",
                    (c["id"],)).fetchone()
                if row and row["updated_at"] >= c["updated_at"]:
                    ignored += 1          # server copy is newer: LWW
                    continue
                self.db.execute(
                    "INSERT INTO card(id,book_id,token_ref,paragraph_ref,"
                    "front_config,fields,fsrs_state,due,deleted,updated_at,"
                    "device_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)"
                    " ON CONFLICT(id) DO UPDATE SET book_id=excluded.book_id,"
                    " token_ref=excluded.token_ref,"
                    " paragraph_ref=excluded.paragraph_ref,"
                    " front_config=excluded.front_config,"
                    " fields=excluded.fields, fsrs_state=excluded.fsrs_state,"
                    " due=excluded.due, deleted=excluded.deleted,"
                    " updated_at=excluded.updated_at,"
                    " device_id=excluded.device_id",
                    (c["id"], c.get("book_id"), c.get("token_ref"),
                     c.get("paragraph_ref"),
                     json.dumps(c.get("front_config", {}), ensure_ascii=False),
                     json.dumps(c.get("fields", {}), ensure_ascii=False),
                     json.dumps(c.get("fsrs_state", {}), ensure_ascii=False),
                     c.get("due"), 1 if c.get("deleted") else 0,
                     c["updated_at"], device))
                applied += 1
            for r in payload.get("review_logs", []):
                self.db.execute(
                    "INSERT OR IGNORE INTO review_log(id,card_id,reviewed_at,"
                    "rating,fsrs_snapshot,device_id) VALUES(?,?,?,?,?,?)",
                    (r["id"], r["card_id"], r["reviewed_at"], r["rating"],
                     json.dumps(r.get("fsrs_snapshot", {}), ensure_ascii=False),
                     device))
        return {"cards": self.all_cards(), "applied": applied,
                "ignored": ignored}

    def all_cards(self):
        out = []
        for row in self.db.execute("SELECT * FROM card ORDER BY id"):
            out.append({
                "id": row["id"], "book_id": row["book_id"],
                "token_ref": row["token_ref"],
                "paragraph_ref": row["paragraph_ref"],
                "front_config": json.loads(row["front_config"]),
                "fields": json.loads(row["fields"]),
                "fsrs_state": json.loads(row["fsrs_state"]),
                "due": row["due"], "deleted": bool(row["deleted"]),
                "updated_at": row["updated_at"]})
        return out

    def review_count(self) -> int:
        return self.db.execute(
            "SELECT COUNT(*) c FROM review_log").fetchone()["c"]

    def close(self):
        self.db.close()
