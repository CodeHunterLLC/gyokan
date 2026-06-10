// Server access (FastAPI over Tailscale). Everything degrades gracefully
// offline — the reader itself never needs the network (SPEC §6).
function base() {
  return localStorage.getItem("pr-api-base") ||
    import.meta.env.VITE_API_BASE || "";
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
