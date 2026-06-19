// Persisted reader view preferences (localStorage). Centralizes every display
// choice so it survives between app uses (SPEC §6 Settings: device-local).
//
// layout       parallel | stacked | jp | en   (side-by-side, stacked, single-lang)
// granularity  sentence | paragraph | page     (how finely reading units are cut)
// flipped      bool   — swap JP/EN order in parallel/stacked (visual only; TTS
//                       still routes by each side's real language, never position)
// scriptMode   furigana | kana | romaji        (JP rendering)
// density      all | rare | none               (furigana density)

export const LAYOUTS = ["parallel", "stacked", "jp", "en"];
export const GRANULARITIES = [
  { id: "sentence", label: "Sentence", short: "S" },
  { id: "paragraph", label: "Paragraph", short: "¶" },
  { id: "page", label: "Page", short: "▤" },
];

export const KEYS = {
  layout: "pr-reader-layout",
  granularity: "pr-reader-granularity",
  flipped: "pr-reader-flipped",
  scriptMode: "pr-reader-script-mode",
  density: "pr-reader-density",
};

const DEFAULTS = {
  layout: "parallel",
  granularity: "paragraph",
  flipped: false,
  scriptMode: "furigana",
  density: "all",
};

function read(key, fallback) {
  try {
    const v = localStorage.getItem(key);
    return v == null ? fallback : v;
  } catch {
    return fallback;
  }
}

export function getViewPrefs() {
  const layout = read(KEYS.layout, DEFAULTS.layout);
  const granularity = read(KEYS.granularity, DEFAULTS.granularity);
  return {
    layout: LAYOUTS.includes(layout) ? layout : DEFAULTS.layout,
    granularity: GRANULARITIES.some((g) => g.id === granularity)
      ? granularity : DEFAULTS.granularity,
    flipped: read(KEYS.flipped, String(DEFAULTS.flipped)) === "true",
    scriptMode: read(KEYS.scriptMode, DEFAULTS.scriptMode),
    density: read(KEYS.density, DEFAULTS.density),
  };
}

export function setViewPref(key, value) {
  try {
    localStorage.setItem(key, typeof value === "boolean" ? String(value) : value);
  } catch { /* storage unavailable */ }
}

/** Single-language quick-swap: jp <-> en. Returns the new layout. */
export function swapSingleLanguage(layout) {
  return layout === "jp" ? "en" : "jp";
}

export function isSingleLanguage(layout) {
  return layout === "jp" || layout === "en";
}

export function isParallelish(layout) {
  return layout === "parallel" || layout === "stacked";
}
