// Pure SRS logic (node-tested). Storage lives in store.js (sql.js, host-run).
import { review } from "./fsrs.js";

export const FRONT_TYPES = ["cloze", "word", "en2jp"];

export function newCardFromToken(token, sentence, sentenceTranslation, bookId,
                                 glossEntry, now = new Date()) {
  return {
    id: crypto.randomUUID(),
    book_id: bookId,
    token_ref: token.jmdict_id ?? null,
    paragraph_ref: token.paragraph_id ?? null,
    front_config: { type: "cloze" },
    fields: {
      surface: token.surface,
      lemma: token.lemma || token.surface,
      reading: glossEntry?.reading || token.reading_kana || "",
      glosses: glossEntry?.glosses ?? [],
      sentence,
      sentence_translation: sentenceTranslation || "",
      source: bookId,
    },
    fsrs_state: null,                       // null until first review
    due: now.toISOString(),                 // new cards: due immediately
    deleted: false,
    dirty: true,
    updated_at: now.toISOString(),
  };
}

/** Front face content per front_config (SPEC §6 Review: configurable). */
export function renderFront(card) {
  const f = card.fields;
  const type = card.front_config?.type ?? "cloze";
  if (type === "word") return { prompt: f.surface, hint: null };
  if (type === "en2jp") {
    return { prompt: (f.glosses || []).join("; ") || f.sentence_translation,
             hint: "→ Japanese?" };
  }
  // cloze: blank the surface inside the sentence
  const blanked = f.sentence && f.surface
    ? f.sentence.split(f.surface).join("＿＿")
    : f.sentence || f.surface;
  return { prompt: blanked, hint: null };
}

export function renderBack(card) {
  const f = card.fields;
  return {
    expression: f.lemma || f.surface,
    reading: f.reading,
    glosses: f.glosses || [],
    sentence: f.sentence,
    sentenceTranslation: f.sentence_translation,
    source: f.source,
  };
}

/** Daily queue: due, not deleted, ordered overdue-first (SPEC §6). */
export function dueCards(cards, now = new Date()) {
  const t = now.toISOString();
  return cards
    .filter((c) => !c.deleted && (c.due ?? "") <= t)
    .sort((a, b) => (a.due < b.due ? -1 : a.due > b.due ? 1 : 0));
}

/** Apply a rating: FSRS update + due date + review log entry. */
export function applyReview(card, rating, now = new Date()) {
  const elapsedDays = card.fsrs_state && card.last_reviewed_at
    ? Math.max(0, (now - new Date(card.last_reviewed_at)) / 86400000)
    : 0;
  const next = review(card.fsrs_state, rating, elapsedDays);
  const due = new Date(now.getTime() + next.interval_days * 86400000);
  const updated = {
    ...card,
    fsrs_state: next,
    due: due.toISOString(),
    last_reviewed_at: now.toISOString(),
    dirty: true,
    updated_at: now.toISOString(),
  };
  const log = {
    id: crypto.randomUUID(),
    card_id: card.id,
    reviewed_at: now.toISOString(),
    rating,
    fsrs_snapshot: next,
  };
  return { card: updated, log };
}

/** Merge server canonical state into local (server already applied LWW;
 * keep local cards that are still dirty AND newer than the server copy). */
export function mergeServerCards(localCards, serverCards) {
  const local = new Map(localCards.map((c) => [c.id, c]));
  const out = [];
  for (const s of serverCards) {
    const l = local.get(s.id);
    if (l && l.dirty && l.updated_at > s.updated_at) out.push(l);
    else out.push({ ...s, dirty: false });
    local.delete(s.id);
  }
  for (const l of local.values()) out.push(l);   // local-only (not yet synced)
  return out;
}
