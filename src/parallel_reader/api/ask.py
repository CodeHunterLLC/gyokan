"""/ask service (SPEC §6 layer 3): live follow-up Q&A about a paragraph or
token, cached into the bundle's ask_cache so repeats are offline.

Chain order per SPEC §7: local Ollama first, cloud fallback. In the dev
sandbox Ollama is unreachable-by-default and there is no cloud egress — tests
inject mock chains; live verification is a HANDOFF item.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

ASK_SYSTEM = """You are a patient Japanese-language tutor inside a parallel-reading \
app. The user is reading a Japanese novel against its official English \
translation and asks about the passage given in CONTEXT. Answer concisely \
(<= 200 words), in English, grounded in the context. If the question is \
unrelated to the passage, answer briefly anyway."""


@dataclass
class AskRequest:
    bundle_id: str
    scope_type: str               # "paragraph" | "token" | "alignment_group"
    scope_id: int
    question: str
    prefer: Optional[str] = None  # "local" | "cloud" | None (SPEC §6 Settings)


def _qhash(question: str) -> str:
    return hashlib.sha256(" ".join(question.lower().split()).encode()).hexdigest()[:32]


def build_context(db, scope_type: str, scope_id: int) -> str:
    if scope_type == "token":
        t = db.execute(
            "SELECT t.*, p.id AS pid, p.text AS ptext FROM token t "
            "JOIN paragraph p ON p.id = t.paragraph_id WHERE t.id=?",
            (scope_id,)).fetchone()
        if not t:
            raise KeyError(f"token {scope_id} not found")
        return (f"Token: {t['surface']} (lemma {t['lemma']}, {t['pos']}, "
                f"reading {t['reading_kana']}, conj {t['conj_form'] or '—'})\n"
                f"In paragraph: {t['ptext']}")
    if scope_type in ("paragraph", "alignment_group"):
        if scope_type == "paragraph":
            rows = db.execute(
                "SELECT group_id FROM alignment WHERE jp_paragraph_id=? "
                "OR en_paragraph_id=? LIMIT 1", (scope_id, scope_id)).fetchone()
            group_id = rows["group_id"] if rows else None
        else:
            group_id = scope_id
        if group_id is None:
            p = db.execute("SELECT text FROM paragraph WHERE id=?",
                           (scope_id,)).fetchone()
            if not p:
                raise KeyError(f"paragraph {scope_id} not found")
            return f"Paragraph: {p['text']}"
        rows = db.execute("""
            SELECT a.relation, a.confidence, pj.text AS jp, pe.text AS en
            FROM alignment a
            LEFT JOIN paragraph pj ON pj.id=a.jp_paragraph_id
            LEFT JOIN paragraph pe ON pe.id=a.en_paragraph_id
            WHERE a.group_id=?""", (group_id,)).fetchall()
        jp = " ".join(r["jp"] for r in rows if r["jp"])
        en = " ".join(r["en"] for r in rows if r["en"])
        an = db.execute(
            "SELECT translation_notes_json FROM analysis WHERE alignment_group_id=?",
            (group_id,)).fetchone()
        notes = f"\nCompile-time notes: {an['translation_notes_json']}" if an else ""
        return (f"Japanese: {jp or '(none — EN-only paragraph)'}\n"
                f"English: {en or '(none — dropped in translation)'}\n"
                f"Alignment: {rows[0]['relation']} "
                f"(confidence {rows[0]['confidence']:.2f}){notes}")
    raise ValueError(f"unknown scope_type {scope_type!r}")


class AskService:
    def __init__(self, bundles_dir: "Path | str", chain=None):
        self.bundles_dir = Path(bundles_dir)
        self._chain = chain   # None -> build lazily (test seam)

    def _get_chain(self, prefer: Optional[str] = None):
        if self._chain is None:
            from ..llm.chain import build_ask_chain
            self._chain = build_ask_chain()
        if prefer in ("local", "cloud") and hasattr(self._chain, "clients"):
            local = [c for c in self._chain.clients
                     if c.name.startswith("ollama")]
            cloud = [c for c in self._chain.clients
                     if not c.name.startswith("ollama")]
            ordered = local + cloud if prefer == "local" else cloud + local
            from ..llm.chain import ChainClient
            return ChainClient(ordered) if ordered else self._chain
        return self._chain

    def ask(self, req: AskRequest) -> dict:
        path = self.bundles_dir / f"{req.bundle_id}.sqlite"
        if not path.exists():
            raise FileNotFoundError(f"bundle {req.bundle_id}")
        db = sqlite3.connect(str(path))
        db.row_factory = sqlite3.Row
        try:
            qh = _qhash(req.question)
            cached = db.execute(
                "SELECT answer, model, created_at FROM ask_cache "
                "WHERE scope_type=? AND scope_id=? AND question_hash=?",
                (req.scope_type, req.scope_id, qh)).fetchone()
            if cached:
                return {"answer": cached["answer"], "model": cached["model"],
                        "cached": True}
            context = build_context(db, req.scope_type, req.scope_id)
            prompt = f"CONTEXT:\n{context}\n\nQUESTION: {req.question}"
            answer, source = self._get_chain(req.prefer).generate_with_source(
                prompt, system=ASK_SYSTEM)
            db.execute(
                "INSERT OR REPLACE INTO ask_cache(scope_type,scope_id,"
                "question_hash,question,answer,model,created_at)"
                " VALUES(?,?,?,?,?,?,?)",
                (req.scope_type, req.scope_id, qh, req.question, answer,
                 source, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
            db.commit()
            return {"answer": answer, "model": source, "cached": False}
        finally:
            db.close()
