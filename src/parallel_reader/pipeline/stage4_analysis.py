"""Stage 4 — compile-time LLM analysis (SPEC §4): chapter-at-a-time, strict
JSON, schema-validated, retry/repair, quota-resumable.

Resumability: a chapter is skipped when every alignment group in it already
has an analysis row. QuotaError mid-book stops the stage (status 'failed',
detail 'quota_exhausted'); completed chapters keep their rows; rerunning the
compile resumes with the remaining chapters.
"""
from __future__ import annotations

import json
from typing import Dict, List

from ..analysis.schema import SchemaError, parse_and_validate
from ..llm.base import QuotaError

SYSTEM_PROMPT = """You are an expert Japanese-English translation analyst helping an \
intermediate-to-advanced Japanese learner study a novel against its official \
English translation. You receive one full chapter in both languages plus the \
paragraph alignment map. For EVERY alignment group you produce study commentary:
- translation_notes: what the translator restructured, merged, split, dropped, \
added, localized, softened, intensified or register-shifted, and the likely \
rationale (register, idiom, pacing, cultural reference). Empty list if faithful.
- grammar_highlights: notable grammar in the JP text with character-offset \
spans into the group's JP text, the pattern name (e.g. 〜ばかりに, \
causative-passive, keigo register shift), and a 1-3 sentence in-context \
explanation. char offsets are 0-based into the concatenated JP text given.
- nuance_flags: short notes on formality/register, speaker attitude, things \
that don't survive translation.
For jp_only groups note what was cut; for en_only groups note what was added.
Respond with STRICT JSON ONLY matching the schema in the user message — no \
markdown, no prose outside the JSON."""

USER_TEMPLATE = """CHAPTER {chapter_idx}: {title}

JAPANESE PARAGRAPHS (index: text):
{jp_block}

ENGLISH PARAGRAPHS (index: text):
{en_block}

ALIGNMENT_MAP_JSON:
{alignment_json}
END_ALIGNMENT_MAP

Output schema (STRICT JSON, all keys required, one entry PER alignment group):
{{"alignment_groups": [{{"group_id": <int>, "translation_notes": [{{"type": \
"<restructure|merge|split|drop|addition|localization|register_shift|softening|\
intensification|idiom|cultural|other>", "note": "<analysis>"}}], \
"grammar_highlights": [{{"char_start": <int>, "char_end": <int>, "pattern": \
"<name>", "explanation": "<1-3 sentences>"}}], "nuance_flags": ["<note>"]}}]}}
group_id values MUST be exactly those in ALIGNMENT_MAP_JSON. grammar_highlight \
spans index into that group's jp_texts joined with a single space."""

MAX_REPAIR_ATTEMPTS = 4


def _chapter_groups(db, chapter_id: int) -> List[dict]:
    rows = db.execute("""
        SELECT a.group_id, a.relation, a.confidence,
               pj.idx AS jp_idx, pj.text AS jp_text,
               pe.idx AS en_idx, pe.text AS en_text
        FROM alignment a
        LEFT JOIN paragraph pj ON pj.id = a.jp_paragraph_id
        LEFT JOIN paragraph pe ON pe.id = a.en_paragraph_id
        WHERE COALESCE(pj.chapter_id, pe.chapter_id) = ?
        ORDER BY a.group_id, a.id""", (chapter_id,)).fetchall()
    groups: Dict[int, dict] = {}
    for r in rows:
        g = groups.setdefault(r["group_id"], {
            "group_id": r["group_id"], "relation": r["relation"],
            "confidence": round(r["confidence"], 3),
            "jp_indices": [], "jp_texts": [], "en_indices": [], "en_texts": []})
        if r["jp_idx"] is not None and r["jp_idx"] not in g["jp_indices"]:
            g["jp_indices"].append(r["jp_idx"])
            g["jp_texts"].append(r["jp_text"])
        if r["en_idx"] is not None and r["en_idx"] not in g["en_indices"]:
            g["en_indices"].append(r["en_idx"])
            g["en_texts"].append(r["en_text"])
    return [groups[k] for k in sorted(groups)]


def build_chapter_prompt(chapter_idx: int, title: str, groups: List[dict]) -> str:
    jp_lines, en_lines = {}, {}
    for g in groups:
        for i, t in zip(g["jp_indices"], g["jp_texts"]):
            jp_lines[i] = t
        for i, t in zip(g["en_indices"], g["en_texts"]):
            en_lines[i] = t
    jp_block = "\n".join(f"{i}: {jp_lines[i]}" for i in sorted(jp_lines))
    en_block = "\n".join(f"{i}: {en_lines[i]}" for i in sorted(en_lines))
    return USER_TEMPLATE.format(
        chapter_idx=chapter_idx, title=title or "(untitled)",
        jp_block=jp_block or "(none)", en_block=en_block or "(none)",
        alignment_json=json.dumps(groups, ensure_ascii=False),
    )


def make_chain(cfg):
    """Test seam: cfg.llm_chain overrides the real chain."""
    chain = getattr(cfg, "llm_chain", None)
    if chain is not None:
        return chain
    from ..llm.chain import build_analysis_chain
    return build_analysis_chain()


def run(bundle, cfg) -> str:
    chain = make_chain(cfg)
    db = bundle.db
    chapters = db.execute(
        "SELECT id, idx, title_jp, title_en FROM chapter ORDER BY idx").fetchall()
    done = skipped = 0
    for ch in chapters:
        groups = _chapter_groups(db, ch["id"])
        if not groups:
            continue
        have = {r["alignment_group_id"] for r in db.execute(
            "SELECT alignment_group_id FROM analysis WHERE alignment_group_id IN "
            f"({','.join(str(g['group_id']) for g in groups)})")}
        if all(g["group_id"] in have for g in groups):
            skipped += 1
            continue
        prompt = build_chapter_prompt(ch["idx"], ch["title_jp"] or ch["title_en"],
                                      groups)
        expected = {g["group_id"]: len(" ".join(g["jp_texts"])) for g in groups}
        text, source = chain.generate_with_source(
            prompt, system=SYSTEM_PROMPT, json_mode=True)
        validated = None
        for attempt in range(MAX_REPAIR_ATTEMPTS + 1):
            try:
                validated = parse_and_validate(text, expected)
                break
            except SchemaError as e:
                if attempt == MAX_REPAIR_ATTEMPTS:
                    raise
                bounds = ", ".join(
                    f"group {gid}: jp_len={n}, char_end≤{n}"
                    for gid, n in sorted(expected.items()))
                repair = (prompt
                          + "\n\nYour previous response was rejected: "
                          + f"{e}\n"
                          + "SPAN_BOUNDS (0-based into each group's JP text, "
                          + "space-joined if multiple): "
                          + bounds
                          + "\nRespond again with STRICT valid JSON only.")
                text, source = chain.generate_with_source(
                    repair, system=SYSTEM_PROMPT, json_mode=True)
        with db:
            for gid, g in validated.items():
                db.execute(
                    "INSERT OR REPLACE INTO analysis(alignment_group_id,"
                    "translation_notes_json,grammar_highlights_json,"
                    "nuance_flags_json,analysis_source) VALUES(?,?,?,?,?)",
                    (gid,
                     json.dumps(g["translation_notes"], ensure_ascii=False),
                     json.dumps(g["grammar_highlights"], ensure_ascii=False),
                     json.dumps(g["nuance_flags"], ensure_ascii=False),
                     source))
        done += 1
    return f"{done} chapters analyzed, {skipped} already complete"
