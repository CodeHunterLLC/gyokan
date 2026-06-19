// Build ordered JP↔EN alignment blocks for one chapter (SPEC §5 parallel reading).
import { LIBERTY_CONFIDENCE_THRESHOLD } from "./focus.js";
import {
  pairSentences,
  splitJpTokensIntoSentences,
  splitTextIntoSentences,
} from "./reader/sentences.js";

/** @returns {Array} aligned blocks (group-level) */
export function alignedBlocksForChapter(bundle, chapterId) {
  const rows = bundle.alignmentsForChapter(chapterId);
  if (!rows.length) {
    return fallbackBlocksByIndex(bundle, chapterId);
  }
  const byGroup = new Map();
  for (const r of rows) {
    if (!byGroup.has(r.group_id)) {
      byGroup.set(r.group_id, {
        groupId: r.group_id,
        relation: r.relation,
        confidence: r.confidence,
        jpIds: new Set(),
        enIds: new Set(),
      });
    }
    const g = byGroup.get(r.group_id);
    if (r.jp_paragraph_id) g.jpIds.add(r.jp_paragraph_id);
    if (r.en_paragraph_id) g.enIds.add(r.en_paragraph_id);
  }
  return [...byGroup.values()]
    .sort((a, b) => a.groupId - b.groupId)
    .map((g) => {
      const jpParagraphs = sortParas(
        [...g.jpIds].map((id) => bundle.paragraphById(id)).filter(Boolean));
      const enParagraphs = sortParas(
        [...g.enIds].map((id) => bundle.paragraphById(id)).filter(Boolean));
      return {
        groupId: g.groupId,
        relation: g.relation,
        confidence: g.confidence,
        liberties: g.relation !== "1to1" ||
          g.confidence < LIBERTY_CONFIDENCE_THRESHOLD,
        jpParagraphs,
        enParagraphs,
        primaryJpId: jpParagraphs[0]?.id ?? null,
        primaryEnId: enParagraphs[0]?.id ?? null,
      };
    });
}

function sortParas(paras) {
  return paras.sort((a, b) => a.idx - b.idx);
}

/** When align pass was skipped: zip JP/EN paragraphs by index. */
function fallbackBlocksByIndex(bundle, chapterId) {
  const jp = bundle.paragraphs(chapterId, "jp");
  const en = bundle.paragraphs(chapterId, "en");
  const n = Math.max(jp.length, en.length);
  const blocks = [];
  for (let i = 0; i < n; i += 1) {
    blocks.push({
      groupId: i + 1,
      relation: "1to1",
      confidence: 1,
      liberties: false,
      jpParagraphs: jp[i] ? [jp[i]] : [],
      enParagraphs: en[i] ? [en[i]] : [],
      primaryJpId: jp[i]?.id ?? null,
      primaryEnId: en[i]?.id ?? null,
    });
  }
  return blocks;
}

export const LAYOUT_MODES = [
  { id: "parallel", label: "Side by side", short: "⇄" },
  { id: "stacked", label: "Stacked", short: "↕" },
  { id: "jp", label: "Japanese", short: "JP" },
  { id: "en", label: "English", short: "EN" },
];

export function layoutClass(layout) {
  if (layout === "stacked") return "layout-stacked";
  if (layout === "jp") return "layout-jp";
  if (layout === "en") return "layout-en";
  return "layout-parallel";
}

/** One row per JP paragraph (plus orphan EN), each with its aligned counterpart(s). */
export function paragraphChunksForChapter(bundle, chapterId) {
  const jpList = bundle.paragraphs(chapterId, "jp");
  const enList = bundle.paragraphs(chapterId, "en");
  const usedEn = new Set();
  const chunks = [];

  for (const jp of jpList) {
    const rows = bundle.alignmentForParagraph(jp.id);
    const enIds = [...new Set(rows.map((r) => r.en_paragraph_id).filter(Boolean))];
    const enParagraphs = enIds
      .map((id) => bundle.paragraphById(id))
      .filter(Boolean)
      .sort((a, b) => a.idx - b.idx);
    enParagraphs.forEach((e) => usedEn.add(e.id));
    const relation = rows[0]?.relation ?? "1to1";
    const confidence = rows[0]?.confidence ?? 1;
    chunks.push({
      id: `jp-${jp.id}`,
      groupId: rows[0]?.group_id ?? jp.id,
      relation,
      confidence,
      liberties: relation !== "1to1" ||
        confidence < LIBERTY_CONFIDENCE_THRESHOLD,
      jp,
      enParagraphs,
      primaryEnId: enParagraphs[0]?.id ?? null,
    });
  }

  for (const en of enList) {
    if (usedEn.has(en.id)) continue;
    chunks.push({
      id: `en-${en.id}`,
      groupId: en.id,
      relation: "gap",
      confidence: 0,
      liberties: true,
      jp: null,
      enParagraphs: [en],
      primaryEnId: en.id,
    });
  }

  if (!chunks.length && (jpList.length || enList.length)) {
    return alignedBlocksForChapter(bundle, chapterId).flatMap((block) => {
      const n = Math.max(block.jpParagraphs.length, block.enParagraphs.length, 1);
      return Array.from({ length: n }, (_, i) => ({
        id: `${block.groupId}-${i}`,
        groupId: block.groupId,
        relation: block.relation,
        confidence: block.confidence,
        liberties: block.liberties,
        jp: block.jpParagraphs[i] ?? null,
        enParagraphs: block.enParagraphs[i]
          ? [block.enParagraphs[i]]
          : (i === 0 ? block.enParagraphs : []),
        primaryEnId: block.enParagraphs[i]?.id ?? block.enParagraphs[0]?.id ?? null,
      }));
    });
  }

  return chunks;
}

// ── Granularity-aware reading units ────────────────────────────────────────
// A "unit" is one card the reader renders. Shape (both granularities):
//   { id, kind, groupId, relation, liberties,
//     pair: {confidence,level,suggestion}|null,          // sentence pairing
//     jp:  { paragraphId, tokens }|null,                 // JP side
//     en:  { paragraphIds:number[], pieces:string[] }|null } // EN side
// Each side carries its own language; TTS routes by that, never by position.

function paragraphUnit(bundle, c) {
  return {
    id: c.id,
    kind: "paragraph",
    groupId: c.groupId,
    relation: c.relation,
    liberties: c.liberties,
    pair: null,
    jp: c.jp ? { paragraphId: c.jp.id, tokens: bundle.tokens(c.jp.id) } : null,
    en: c.enParagraphs?.length
      ? { paragraphIds: c.enParagraphs.map((p) => p.id),
          pieces: c.enParagraphs.map((p) => p.text) }
      : null,
  };
}

function sentenceUnitsFromChunk(bundle, c) {
  const jpTokens = c.jp ? bundle.tokens(c.jp.id) : [];
  const jpSentences = splitJpTokensIntoSentences(jpTokens);          // token[][]
  const enText = (c.enParagraphs || []).map((p) => p.text).join(" ");
  const enSentences = enText ? splitTextIntoSentences(enText, "en") : []; // string[]
  const enIds = (c.enParagraphs || []).map((p) => p.id);
  const rows = pairSentences(jpSentences, enSentences, {
    groupConfidence: c.confidence,
    relation: c.relation,
  });
  return rows.map((row, i) => ({
    id: `${c.id}-s${i}`,
    kind: "sentence",
    groupId: c.groupId,
    relation: c.relation,
    liberties: c.liberties,
    pair: { confidence: row.confidence, level: row.level, suggestion: row.suggestion },
    jp: row.jp && c.jp
      ? { paragraphId: c.jp.id, tokens: row.jp }
      : null,
    en: row.en
      ? { paragraphIds: enIds, pieces: [row.en] }
      : null,
  }));
}

/** Reading units for a chapter at the chosen granularity.
 * "page" uses paragraph units (the Pager paginates them by measured height). */
export function readingUnitsForChapter(bundle, chapterId, granularity) {
  const chunks = paragraphChunksForChapter(bundle, chapterId);
  if (granularity === "sentence") {
    return chunks.flatMap((c) => sentenceUnitsFromChunk(bundle, c));
  }
  return chunks.map((c) => paragraphUnit(bundle, c));
}

/** Joined JP text of a unit (for TTS sentence-splitting). */
export function unitJpText(unit) {
  return unit.jp ? unit.jp.tokens.map((t) => t.surface).join("") : "";
}

/** Joined EN text of a unit (for TTS sentence-splitting). */
export function unitEnText(unit) {
  return unit.en ? unit.en.pieces.join(" ") : "";
}
