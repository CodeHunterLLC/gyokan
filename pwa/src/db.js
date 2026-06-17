// Bundle access via sql.js (WASM SQLite). The bundle is the product (SPEC §2):
// every query here is a plain lookup — no inference at read time.
import initSqlJs from "sql.js";
import wasmUrl from "sql.js/dist/sql-wasm.wasm?url";

let SQL = null;

export async function initSql() {
  if (!SQL) SQL = await initSqlJs({ locateFile: () => wasmUrl });
  return SQL;
}

function rows(db, sql, params = []) {
  const stmt = db.prepare(sql);
  stmt.bind(params);
  const out = [];
  while (stmt.step()) out.push(stmt.getAsObject());
  stmt.free();
  return out;
}

export class BookBundle {
  /** @param {Uint8Array} bytes raw .sqlite file */
  constructor(sqlModule, bytes) {
    this.db = new sqlModule.Database(bytes);
  }

  meta() {
    const r = rows(this.db, "SELECT title_jp, title_en, manifest_json FROM book LIMIT 1");
    if (!r.length) return null;
    return { ...r[0], manifest: r[0].manifest_json ? JSON.parse(r[0].manifest_json) : null };
  }

  chapters() {
    return rows(this.db, "SELECT id, idx, title_jp, title_en FROM chapter ORDER BY idx");
  }

  paragraphs(chapterId, lang = "jp") {
    return rows(this.db,
      "SELECT id, idx, text, html_original FROM paragraph WHERE chapter_id=? AND lang=? ORDER BY idx",
      [chapterId, lang]);
  }

  tokens(paragraphId) {
    return rows(this.db,
      "SELECT idx, surface, lemma, reading_kana, pos, conj_type, conj_form, char_start, char_end, jmdict_id" +
      " FROM token WHERE paragraph_id=? ORDER BY idx", [paragraphId]);
  }

  gloss(jmdictId) {
    const r = rows(this.db,
      "SELECT jmdict_id, kanji, reading, pos, glosses_json FROM jmdict_entry WHERE jmdict_id=?",
      [jmdictId]);
    if (!r.length) return null;
    return { ...r[0], glosses: JSON.parse(r[0].glosses_json) };
  }

  audioSegments(chapterId) {
    return rows(this.db,
      "SELECT s.* FROM audio_segment s JOIN paragraph p ON p.id=s.paragraph_id" +
      " WHERE p.chapter_id=? ORDER BY s.lang, s.start_ms", [chapterId]);
  }

  // Phase 3 consumes these (focus mode); harmless to expose now.
  alignmentForParagraph(paragraphId) {
    return rows(this.db,
      "SELECT id, jp_paragraph_id, en_paragraph_id, confidence, relation, group_id" +
      " FROM alignment WHERE jp_paragraph_id=? OR en_paragraph_id=?",
      [paragraphId, paragraphId]);
  }

  alignmentsForChapter(chapterId) {
    return rows(this.db, `
      SELECT a.id, a.jp_paragraph_id, a.en_paragraph_id, a.confidence,
             a.relation, a.group_id
      FROM alignment a
      LEFT JOIN paragraph pj ON pj.id = a.jp_paragraph_id
      LEFT JOIN paragraph pe ON pe.id = a.en_paragraph_id
      WHERE pj.chapter_id = ? OR pe.chapter_id = ?
      ORDER BY a.group_id, pj.idx, pe.idx
    `, [chapterId, chapterId]);
  }

  analysisForGroup(groupId) {
    const r = rows(this.db,
      "SELECT * FROM analysis WHERE alignment_group_id=?", [groupId]);
    if (!r.length) return null;
    const a = r[0];
    const parse = (x) => (x ? JSON.parse(x) : null);
    return {
      translation_notes: parse(a.translation_notes_json),
      grammar_highlights: parse(a.grammar_highlights_json),
      nuance_flags: parse(a.nuance_flags_json),
      analysis_source: a.analysis_source,
    };
  }

  paragraphById(id) {
    const r = rows(this.db, "SELECT id, chapter_id, idx, lang, text FROM paragraph WHERE id=?", [id]);
    return r.length ? r[0] : null;
  }

  close() { this.db.close(); }
}

export async function openBundle(bytes) {
  const sqlModule = await initSql();
  return new BookBundle(sqlModule, bytes);
}
