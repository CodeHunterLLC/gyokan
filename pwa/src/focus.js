// Paragraph focus mode + layered lookup helpers (SPEC §6). Pure logic over
// bundle query results — node/vitest testable with a fake bundle.

export const LIBERTY_CONFIDENCE_THRESHOLD = 0.45;

/** Assemble everything the focus sheet needs for one (JP) paragraph. */
export function focusDataForParagraph(bundle, paragraphId) {
  const rows = bundle.alignmentForParagraph(paragraphId);
  if (!rows.length) return null;
  const groupId = rows[0].group_id;
  const jpIds = [...new Set(rows.map((r) => r.jp_paragraph_id).filter(Boolean))];
  const enIds = [...new Set(rows.map((r) => r.en_paragraph_id).filter(Boolean))];
  const jp = jpIds.map((id) => bundle.paragraphById(id)).filter(Boolean);
  const en = enIds.map((id) => bundle.paragraphById(id)).filter(Boolean);
  const relation = rows[0].relation;
  const confidence = rows[0].confidence;
  const liberties =
    relation !== "1to1" || confidence < LIBERTY_CONFIDENCE_THRESHOLD;
  return {
    groupId,
    relation,
    confidence,
    liberties,
    jpTexts: jp.map((p) => p.text),
    enTexts: en.map((p) => p.text),
    analysis: bundle.analysisForGroup(groupId),
  };
}

/** Offset of this paragraph's text inside the group's joined JP text
 * (grammar_highlight spans index into jp_texts joined with single spaces). */
export function paragraphOffsetInGroup(jpTexts, paragraphText) {
  let off = 0;
  for (const t of jpTexts) {
    if (t === paragraphText) return off;
    off += t.length + 1; // join with single space
  }
  return -1;
}

/** Layer-2 lookup: the compile-time grammar highlight covering this token. */
export function highlightForToken(bundle, paragraphId, token) {
  const para = bundle.paragraphById(paragraphId);
  const data = focusDataForParagraph(bundle, paragraphId);
  if (!para || !data || !data.analysis) return null;
  const off = paragraphOffsetInGroup(data.jpTexts, para.text);
  if (off < 0) return null;
  const start = off + token.char_start;
  const end = off + token.char_end;
  const hits = (data.analysis.grammar_highlights || []).filter(
    (h) => h.char_start < end && start < h.char_end
  );
  return hits.length ? { ...hits[0], groupJpText: data.jpTexts.join(" ") } : null;
}
