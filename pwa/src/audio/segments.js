// Pure audio/karaoke logic (SPEC §6 Audio) — node-tested in-sandbox.

/** Segment rows for one paragraph+lang (bundle audio_segment rows). */
export function segmentFor(segments, paragraphId, lang) {
  const pid = Number(paragraphId);
  return segments.find(
    (s) => Number(s.paragraph_id) === pid && s.lang === lang,
  ) ?? null;
}

/** Karaoke: index of the word being spoken at t_ms, -1 outside. words =
 * parsed words_json [[word, start_ms, end_ms], ...]. Binary search — m4b
 * chapters can hold thousands of words. */
export function wordIndexAt(words, tMs) {
  if (!words || !words.length) return -1;
  let lo = 0, hi = words.length - 1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    const [, s, e] = words[mid];
    if (tMs < s) hi = mid - 1;
    else if (tMs >= e) lo = mid + 1;
    else return mid;
  }
  return -1;
}

/** Which paragraph is being spoken at tMs in a shared file (m4b)?
 * segments must be same-lang, sorted by start_ms. */
export function paragraphAt(segments, tMs) {
  for (const s of segments) {
    if (tMs >= s.start_ms && tMs < s.end_ms) return s.paragraph_id;
  }
  return null;
}

/** Continuous play: the next segment after this one (same lang, file order). */
export function nextSegment(segments, current) {
  const ordered = segments
    .filter((s) => s.lang === current.lang)
    .sort((a, b) => a.start_ms - b.start_ms || a.paragraph_id - b.paragraph_id);
  const i = ordered.findIndex(
    (s) => s.paragraph_id === current.paragraph_id);
  return i >= 0 && i + 1 < ordered.length ? ordered[i + 1] : null;
}

/** Language toggle (SPEC §6): the aligned counterpart paragraph's segment.
 * alignRows = bundle.alignmentForParagraph(paragraphId). */
export function counterpartSegment(alignRows, segments, paragraphId, wantLang) {
  for (const r of alignRows) {
    const other = wantLang === "en" ? r.en_paragraph_id : r.jp_paragraph_id;
    if (other) {
      const seg = segmentFor(segments, other, wantLang);
      if (seg) return seg;
    }
  }
  return null;
}

export const SPEEDS = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0];
