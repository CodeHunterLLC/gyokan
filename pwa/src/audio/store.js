// Audio pack download + OPFS storage (SPEC §6 Offline: audio packs are a
// separate optional download to keep text sync light).
function BASEF() {
  return localStorage.getItem("pr-api-base") ||
    import.meta.env.VITE_API_BASE || "";
}

async function audioDir(bundleId, create = false) {
  const root = await navigator.storage.getDirectory();
  const packs = await root.getDirectoryHandle("audio", { create: true });
  return packs.getDirectoryHandle(bundleId, { create });
}

export async function hasAudioPack(bundleId) {
  try {
    await audioDir(bundleId);
    return true;
  } catch {
    return false;
  }
}

export async function downloadAudioPack(bundleId, onProgress) {
  const res = await fetch(`${BASEF()}/bundles/${encodeURIComponent(bundleId)}/audio`);
  if (!res.ok) throw new Error(`audio manifest: HTTP ${res.status}`);
  const manifest = await res.json();
  const dir = await audioDir(bundleId, true);
  let done = 0;
  for (const item of manifest) {
    const r = await fetch(
      `${BASEF()}/bundles/${encodeURIComponent(bundleId)}/audio/${item.path}`);
    if (!r.ok) throw new Error(`audio ${item.path}: HTTP ${r.status}`);
    const parts = item.path.split("/");
    let d = dir;
    for (const seg of parts.slice(0, -1)) {
      d = await d.getDirectoryHandle(seg, { create: true });
    }
    const fh = await d.getFileHandle(parts[parts.length - 1], { create: true });
    const w = await fh.createWritable();
    await w.write(await r.arrayBuffer());
    await w.close();
    done += 1;
    if (onProgress) onProgress(done / manifest.length);
  }
  return manifest.length;
}

/** Object URL for a stored audio file; null when not downloaded (caller may
 * fall back to the streaming server URL). Revoke URLs when done. */
export async function audioUrl(bundleId, fileRef) {
  try {
    const parts = fileRef.split("/");
    let d = await audioDir(bundleId);
    for (const seg of parts.slice(0, -1)) d = await d.getDirectoryHandle(seg);
    const fh = await d.getFileHandle(parts[parts.length - 1]);
    return URL.createObjectURL(await fh.getFile());
  } catch {
    return null;
  }
}

export function streamingUrl(bundleId, fileRef) {
  return `${BASEF()}/bundles/${encodeURIComponent(bundleId)}/audio/${fileRef}`;
}

export async function deleteAudioPack(bundleId) {
  const root = await navigator.storage.getDirectory();
  const packs = await root.getDirectoryHandle("audio", { create: true });
  await packs.removeEntry(bundleId, { recursive: true });
}

export async function audioPackSize(bundleId) {
  try {
    let total = 0;
    async function walk(dir) {
      for await (const [, h] of dir.entries()) {
        if (h.kind === "file") total += (await h.getFile()).size;
        else await walk(h);
      }
    }
    await walk(await (async () => {
      const root = await navigator.storage.getDirectory();
      const packs = await root.getDirectoryHandle("audio");
      return packs.getDirectoryHandle(bundleId);
    })());
    return total;
  } catch {
    return 0;
  }
}
