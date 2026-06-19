// Sentence-level logic for the reader (SPEC §5: sentence pairing is best-effort
// WITHIN paragraph-aligned groups — the bundle has no stored sentence pairs).
// Pure & node-testable: no DOM, no storage, no network.
//
// Splitting is intentionally conservative: it will not break a sentence at an
// ender that sits inside quotes and is followed by more of the same sentence
// (e.g. 「おはよう！」と言った。 or "Really?" she asked.), because over-splitting
// dialogue ruins light-novel reading. Ellipsis (…/‥) is never a boundary.

const JP_ENDER = "。！？!?";
const EN_ENDER = ".!?";
const JP_CLOSER = "」』）)”’\"'】》〕";
const EN_CLOSER = "”’\"')]";
// JP quotative / conjunctive continuations that follow closed quotes
const JP_CONT = "とてで、，";

function isEnder(ch, lang) {
  return (lang === "jp" ? JP_ENDER : EN_ENDER).includes(ch);
}
function isCloser(ch, lang) {
  return (lang === "jp" ? JP_CLOSER : EN_CLOSER).includes(ch);
}

/** Decide whether a sentence boundary is real given what follows the ender run. */
function isBoundary(nextChar, absorbedCloser, lang) {
  if (nextChar === "") return true;                 // end of text
  if (lang === "jp") {
    return !(absorbedCloser && JP_CONT.includes(nextChar));
  }
  return /[A-Z“"‘(]/.test(nextChar);                // EN: new sentence capitalised/quoted
}

/** Split raw text into sentence strings (used for TTS sequencing + EN display). */
export function splitTextIntoSentences(text, lang) {
  const s = (text || "").trim();
  if (!s) return [];
  const out = [];
  let start = 0;
  let i = 0;
  while (i < s.length) {
    if (!isEnder(s[i], lang)) { i += 1; continue; }
    let j = i + 1;
    while (j < s.length && isEnder(s[j], lang)) j += 1;
    let absorbedCloser = false;
    while (j < s.length && isCloser(s[j], lang)) { j += 1; absorbedCloser = true; }
    let k = j;
    while (k < s.length && /\s/.test(s[k])) k += 1;
    const next = k < s.length ? s[k] : "";
    if (isBoundary(next, absorbedCloser, lang)) {
      const piece = s.slice(start, j).trim();
      if (piece) out.push(piece);
      start = j;
      i = j;
    } else {
      i = j;
    }
  }
  const tail = s.slice(start).trim();
  if (tail) out.push(tail);
  return out.length ? out : [s];
}

/** Split JP token rows into sentences (token[][]) so each sentence renders with
 * its own furigana, using the same conservative boundary rule. */
export function splitJpTokensIntoSentences(tokens) {
  if (!tokens || !tokens.length) return [];
  const sentences = [];
  let cur = [];
  for (let i = 0; i < tokens.length; i += 1) {
    const t = tokens[i];
    cur.push(t);
    const lastCh = t.surface[t.surface.length - 1] || "";
    if (!isEnder(lastCh, "jp")) continue;
    let absorbedCloser = false;
    let j = i + 1;
    while (j < tokens.length &&
           [...tokens[j].surface].every((c) => isCloser(c, "jp") || /\s/.test(c))) {
      cur.push(tokens[j]);
      absorbedCloser = true;
      j += 1;
    }
    const nextTok = tokens[j];
    const nextCh = nextTok ? (nextTok.surface[0] || "") : "";
    if (isBoundary(nextCh, absorbedCloser, "jp")) {
      sentences.push(cur);
      cur = [];
      i = j - 1;
    } else {
      i = j - 1;
    }
  }
  if (cur.length) sentences.push(cur);
  return sentences.length ? sentences : [tokens];
}

/** Map a 0..1 confidence to a level for badge colour + messaging. */
export function confidenceLevel(value) {
  if (value >= 0.66) return "high";
  if (value >= 0.4) return "medium";
  return "low";
}

const SUGGEST = {
  high: null,
  medium: "Sentence pairing is approximate here — switch to Paragraph view to "
    + "see the full context together.",
  low: "Sentences were reordered or merged in translation — Paragraph or Page "
    + "view will line them up more reliably.",
};

/**
 * Best-effort pair two sentence lists by order, with a per-row confidence.
 * jpItems / enItems are opaque (token[][] for JP, string[] for EN, or strings
 * in tests). Returns one row per index up to the longer side; a missing side is
 * null (renders as a one-sided row — the "extra sentence stacks" case).
 */
export function pairSentences(jpItems, enItems, opts = {}) {
  const jp = jpItems || [];
  const en = enItems || [];
  const base = typeof opts.groupConfidence === "number" ? opts.groupConfidence : 1;
  const relation = opts.relation || "1to1";
  const countMatch = jp.length === en.length && jp.length > 0;
  const relPenalty = relation === "1to1" ? 1 : 0.7;
  const n = Math.max(jp.length, en.length);
  const rows = [];
  for (let i = 0; i < n; i += 1) {
    const j = jp[i] ?? null;
    const e = en[i] ?? null;
    let conf = base * relPenalty;
    if (j == null || e == null) conf *= 0.35;
    else if (!countMatch) conf *= 0.55;
    conf = Math.max(0, Math.min(1, conf));
    const level = confidenceLevel(conf);
    rows.push({
      index: i,
      jp: j,
      en: e,
      confidence: conf,
      level,
      countMatch,
      suggestion: (j == null || e == null)
        ? "No direct counterpart — content was added or dropped in translation."
        : SUGGEST[level],
    });
  }
  return rows;
}
