// Server access (FastAPI over Tailscale). Everything degrades gracefully
// offline — the reader itself never needs the network (SPEC §6).
import { downloadAudioPack } from "./audio/store.js";
import { storeBundle } from "./opfs.js";

/** API root — Settings override, build env, or same-origin when co-hosted with FastAPI. */
export function apiBase() {
  const stored = localStorage.getItem("pr-api-base") ||
    import.meta.env.VITE_API_BASE;
  if (stored) return String(stored).replace(/\/$/, "");
  if (typeof window !== "undefined") {
    const { protocol, hostname, origin } = window.location;
    if (hostname && (protocol === "http:" || protocol === "https:")) {
      return origin;
    }
  }
  return "";
}

function base() {
  return apiBase();
}

/** Absolute or same-origin relative API path (e.g. `/tts`). */
export function apiUrl(path) {
  const p = path.startsWith("/") ? path : `/${path}`;
  const base = apiBase();
  return base ? `${base}${p}` : p;
}

export async function fetchBundleCatalog() {
  const res = await fetch(`${base()}/bundles`, { signal: AbortSignal.timeout(4000) });
  if (!res.ok) throw new Error(`catalog: HTTP ${res.status}`);
  return res.json();
}

export async function downloadBundle(id, onProgress) {
  const res = await fetch(`${base()}/bundles/${encodeURIComponent(id)}`);
  if (!res.ok) throw new Error(`bundle ${id}: HTTP ${res.status}`);
  const total = Number(res.headers.get("content-length")) || 0;
  const reader = res.body.getReader();
  const chunks = [];
  let received = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    received += value.length;
    if (onProgress && total) onProgress(received / total);
  }
  const out = new Uint8Array(received);
  let off = 0;
  for (const c of chunks) { out.set(c, off); off += c.length; }
  return out;
}

/** Text bundle + audio pack in one pass (full offline experience). */
export async function downloadBundleWithAudio(id, onProgress) {
  const cat = await fetchBundleCatalog().catch(() => []);
  const row = cat.find((b) => b.id === id);
  const hasAudio = row?.has_audio ?? false;

  const bytes = await downloadBundle(id, (p) => {
    if (onProgress) onProgress(hasAudio ? p * 0.35 : p);
  });
  await storeBundle(id, bytes);

  if (hasAudio) {
    await downloadAudioPack(id, (p) => {
      if (onProgress) onProgress(0.35 + p * 0.65);
    });
  } else if (onProgress) {
    onProgress(1);
  }
}

export async function uploadIngest({ output, jp, en, en_audiobook }) {
  const fd = new FormData();
  fd.append("output", output);
  fd.append("jp", jp);
  fd.append("en", en);
  if (en_audiobook) fd.append("en_audiobook", en_audiobook);
  const res = await fetch(`${base()}/ingest/upload`, { method: "POST", body: fd });
  if (!res.ok) {
    const msg = await res.text();
    throw new Error(`upload: HTTP ${res.status} ${msg.slice(0, 200)}`);
  }
  return res.json();
}

export async function pollIngest(jobId) {
  const res = await fetch(`${base()}/ingest/${encodeURIComponent(jobId)}`);
  if (!res.ok) throw new Error(`ingest poll: HTTP ${res.status}`);
  return res.json();
}

export async function ask(payload) {
  const prefer = localStorage.getItem("pr-ask-prefer");
  if (prefer === "local" || prefer === "cloud") {
    payload = { ...payload, prefer };
  }
  const res = await fetch(`${base()}/ask`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`ask: HTTP ${res.status}`);
  return res.json();
}

export async function fetchEdgeVoices(locale) {
  const q = locale ? `?locale=${encodeURIComponent(locale)}` : "";
  const res = await fetch(`${base()}/voices/edge${q}`, {
    signal: AbortSignal.timeout(8000),
  });
  if (!res.ok) throw new Error(`edge voices: HTTP ${res.status}`);
  return res.json();
}

export async function fetchOfflineVoices() {
  const res = await fetch(`${base()}/voices/offline`, {
    signal: AbortSignal.timeout(4000),
  });
  if (!res.ok) throw new Error(`offline voices: HTTP ${res.status}`);
  return res.json();
}
