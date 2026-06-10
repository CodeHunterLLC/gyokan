// OPFS bundle store (SPEC §6 Offline): bundles persist on-device.
const DIR = "bundles";

async function bundlesDir() {
  const root = await navigator.storage.getDirectory();
  return root.getDirectoryHandle(DIR, { create: true });
}

export async function listStoredBundles() {
  try {
    const dir = await bundlesDir();
    const names = [];
    for await (const [name, handle] of dir.entries()) {
      if (handle.kind === "file" && name.endsWith(".sqlite")) {
        names.push(name.replace(/\.sqlite$/, ""));
      }
    }
    return names.sort();
  } catch {
    return []; // OPFS unavailable (old browser / insecure context)
  }
}

export async function storeBundle(id, bytes) {
  const dir = await bundlesDir();
  const fh = await dir.getFileHandle(`${id}.sqlite`, { create: true });
  const w = await fh.createWritable();
  await w.write(bytes);
  await w.close();
}

export async function loadBundle(id) {
  const dir = await bundlesDir();
  const fh = await dir.getFileHandle(`${id}.sqlite`);
  const file = await fh.getFile();
  return new Uint8Array(await file.arrayBuffer());
}

export async function deleteBundle(id) {
  const dir = await bundlesDir();
  await dir.removeEntry(`${id}.sqlite`);
}

export async function bundleSize(id) {
  try {
    const dir = await bundlesDir();
    const fh = await dir.getFileHandle(`${id}.sqlite`);
    return (await fh.getFile()).size;
  } catch {
    return 0;
  }
}
