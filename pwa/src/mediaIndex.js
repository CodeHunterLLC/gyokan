// Shared media-index client (OPT-IN, default OFF). When no index URL is
// configured, every function returns null/false and callers fall back to the
// app's existing per-app catalog — so the reader behaves exactly as today
// until you "turn it on" by setting the URL (Settings or VITE_MEDIA_INDEX_URL).
//
// See docs/spec-shared-media-index.md. Pure helpers are node-tested; the fetch
// wrappers degrade gracefully (return null) when off or unreachable.

const STORAGE_KEY = "pr-media-index-url";

/** Configured index base URL, or "" when the feature is off. */
export function mediaIndexBase() {
  try {
    const stored = (typeof localStorage !== "undefined"
      && localStorage.getItem(STORAGE_KEY)) || "";
    const env = (typeof import.meta !== "undefined" && import.meta.env
      && import.meta.env.VITE_MEDIA_INDEX_URL) || "";
    const base = stored || env || "";
    return base ? String(base).replace(/\/$/, "") : "";
  } catch {
    return "";
  }
}

export function mediaIndexEnabled() {
  return !!mediaIndexBase();
}

/** Kinds the Parallel Reader can actually open (a compiled bundle, or a JP/EN
 * EPUB pair it can compile). Audiobooks-only items and asset images are still
 * listed by the index for other apps, just not opened here. */
export function readerUsableKinds() {
  return ["bundle", "epub_pair"];
}
export function isReaderUsable(item) {
  return readerUsableKinds().includes(item && item.kind);
}

/** Map a shared media item to the library catalog shape App.jsx already uses. */
export function toLibraryItem(m) {
  const meta = m.meta || {};
  return {
    id: m.id,
    title_jp: m.title_jp || null,
    title_en: m.title_en || null,
    has_audio: !!m.has_audio,
    kind: m.kind,
    source: "shared",
    cover_ref: m.cover_ref || null,
    counts: meta.counts || {},
    size_bytes: meta.size_bytes || 0,
    audio_size_bytes: meta.audio_size_bytes || 0,
    source_paths: m.source_paths || {},
  };
}

function timeout(ms) {
  if (typeof AbortSignal !== "undefined" && AbortSignal.timeout) {
    return AbortSignal.timeout(ms);
  }
  return undefined;
}

/** List shared media (reader-usable kinds by default). Returns null when the
 * feature is off or the index is unreachable, so callers keep their fallback. */
export async function fetchSharedMedia(opts = {}) {
  const base = mediaIndexBase();
  if (!base) return null;
  try {
    const params = new URLSearchParams();
    if (opts.kind) params.set("kind", opts.kind);
    if (opts.q) params.set("q", opts.q);
    const qs = params.toString();
    const res = await fetch(`${base}/media${qs ? `?${qs}` : ""}`,
      { signal: timeout(4000) });
    if (!res.ok) return null;
    const rows = await res.json();
    const items = rows.map(toLibraryItem);
    return opts.readerOnly === false ? items : items.filter(isReaderUsable);
  } catch {
    return null;
  }
}

/** Register/update an item in the shared index (called after an upload).
 * No-op (returns null) when the feature is off. */
export async function registerSharedMedia(item) {
  const base = mediaIndexBase();
  if (!base) return null;
  try {
    const res = await fetch(`${base}/media`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(item),
      signal: timeout(6000),
    });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}
