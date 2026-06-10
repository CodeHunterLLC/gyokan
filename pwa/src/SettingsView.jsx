import React, { useEffect, useState } from "react";
import { deleteBundle, listStoredBundles, bundleSize } from "./opfs.js";
import { audioPackSize, deleteAudioPack, hasAudioPack,
         downloadAudioPack } from "./audio/store.js";

// Settings (SPEC §6): theme, /ask model preference, server address, and
// bundle/audio storage management. HOST-VERIFY with the sql.js/OPFS stack.
export default function SettingsView({ onClose }) {
  const [apiBase, setApiBase] = useState(
    localStorage.getItem("pr-api-base") || "");
  const [prefer, setPrefer] = useState(
    localStorage.getItem("pr-ask-prefer") || "local");
  const [theme, setTheme] = useState(
    localStorage.getItem("pr-theme") || "dark");
  const [storage, setStorage] = useState([]);
  const [busy, setBusy] = useState(null);

  async function refresh() {
    const ids = await listStoredBundles();
    const rows = [];
    for (const id of ids) {
      rows.push({
        id,
        bundleBytes: await bundleSize(id),
        audioBytes: (await hasAudioPack(id)) ? await audioPackSize(id) : 0,
      });
    }
    setStorage(rows);
  }

  useEffect(() => { refresh(); }, []);

  function saveApiBase(v) {
    setApiBase(v);
    if (v) localStorage.setItem("pr-api-base", v);
    else localStorage.removeItem("pr-api-base");
  }

  function savePrefer(v) {
    setPrefer(v);
    localStorage.setItem("pr-ask-prefer", v);
  }

  function saveTheme(v) {
    setTheme(v);
    localStorage.setItem("pr-theme", v);
    document.documentElement.dataset.theme = v;
  }

  const mb = (n) => `${(n / 1024 / 1024).toFixed(1)} MB`;

  return (
    <div>
      <header className="appbar">
        <button onClick={onClose} aria-label="back">←</button>
        <h1>Settings</h1>
      </header>

      <section className="settings-block">
        <h3>Server</h3>
        <label>API address (empty = same origin)
          <input value={apiBase} placeholder="http://100.x.y.z:8500"
                 onChange={(e) => saveApiBase(e.target.value.trim())} />
        </label>
      </section>

      <section className="settings-block">
        <h3>Ask model preference</h3>
        <select value={prefer} onChange={(e) => savePrefer(e.target.value)}>
          <option value="local">local first (Ollama — fast, private)</option>
          <option value="cloud">cloud first (Gemini/OpenRouter)</option>
        </select>
      </section>

      <section className="settings-block">
        <h3>Theme</h3>
        <select value={theme} onChange={(e) => saveTheme(e.target.value)}>
          <option value="dark">dark</option>
          <option value="light">light</option>
        </select>
      </section>

      <section className="settings-block">
        <h3>Storage</h3>
        {storage.length === 0 && <div className="status">No bundles stored.</div>}
        {storage.map((s) => (
          <div key={s.id} className="storage-row">
            <div>
              <b>{s.id}</b>
              <div className="status">
                bundle {mb(s.bundleBytes)}
                {s.audioBytes > 0 && ` · audio ${mb(s.audioBytes)}`}
              </div>
            </div>
            <div className="storage-actions">
              {s.audioBytes > 0 ? (
                <button disabled={busy === s.id}
                        onClick={async () => {
                          await deleteAudioPack(s.id);
                          refresh();
                        }}>drop audio</button>
              ) : (
                <button disabled={busy === s.id}
                        onClick={async () => {
                          setBusy(s.id);
                          try { await downloadAudioPack(s.id); }
                          catch { /* offline */ }
                          setBusy(null);
                          refresh();
                        }}>{busy === s.id ? "…" : "get audio"}</button>
              )}
              <button onClick={async () => {
                await deleteBundle(s.id);
                try { await deleteAudioPack(s.id); } catch { /* none */ }
                refresh();
              }}>delete</button>
            </div>
          </div>
        ))}
      </section>
    </div>
  );
}
