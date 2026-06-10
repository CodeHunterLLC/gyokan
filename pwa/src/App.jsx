import React, { useCallback, useEffect, useState } from "react";
import { fetchBundleCatalog, downloadBundle } from "./api.js";
import { listStoredBundles, loadBundle, storeBundle } from "./opfs.js";
import { openBundle } from "./db.js";
import ReaderView from "./reader/ReaderView.jsx";
import ReviewView from "./review/ReviewView.jsx";
import SettingsView from "./SettingsView.jsx";

export default function App() {
  const [stored, setStored] = useState([]);
  const [catalog, setCatalog] = useState([]);
  const [serverError, setServerError] = useState(null);
  const [progress, setProgress] = useState(null);
  const [open, setOpen] = useState(null);   // { id, bundle }
  const [view, setView] = useState("library"); // library | review
  const [error, setError] = useState(null);

  const refresh = useCallback(async () => {
    setStored(await listStoredBundles());
    try {
      setCatalog(await fetchBundleCatalog());
      setServerError(null);
    } catch (e) {
      setServerError("Server unreachable — offline library only.");
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  async function openStored(id) {
    try {
      const bytes = await loadBundle(id);
      setOpen({ id, bundle: await openBundle(bytes) });
    } catch (e) {
      setError(`Could not open ${id}: ${e.message}`);
    }
  }

  async function download(id) {
    try {
      setProgress(0);
      const bytes = await downloadBundle(id, setProgress);
      await storeBundle(id, bytes);
      setProgress(null);
      await refresh();
    } catch (e) {
      setProgress(null);
      setError(`Download failed: ${e.message}`);
    }
  }

  if (view === "settings") {
    return <SettingsView onClose={() => { setView("library"); refresh(); }} />;
  }

  if (view === "review") {
    return <ReviewView onClose={() => setView("library")}
                       onJumpToBook={async (bookId) => {
                         setView("library");
                         await openStored(bookId);
                       }} />;
  }

  if (open) {
    return (
      <ReaderView
        bundle={open.bundle}
        bundleId={open.id}
        onClose={() => { open.bundle.close(); setOpen(null); }}
      />
    );
  }

  const storedSet = new Set(stored);
  const downloadable = catalog.filter((b) => !storedSet.has(b.id));

  return (
    <div>
      <header className="appbar">
        <h1>Parallel Reader</h1>
        <button onClick={() => setView("review")} aria-label="review">
          review
        </button>
        <button onClick={() => setView("settings")} aria-label="settings">
          ⚙
        </button>
      </header>
      {error && <div className="status error" onClick={() => setError(null)}>{error}</div>}
      <h2>On this device</h2>
      {stored.length === 0 && <div className="status">No bundles stored yet.</div>}
      {stored.map((id) => (
        <div key={id} className="card" onClick={() => openStored(id)}>
          <div className="t-jp">{id}</div>
          <div className="meta">stored offline — tap to read</div>
        </div>
      ))}
      <h2>On the server</h2>
      {serverError && <div className="status">{serverError}</div>}
      {downloadable.map((b) => (
        <div key={b.id} className="card" onClick={() => download(b.id)}>
          <div className="t-jp">{b.title_jp || b.id}</div>
          {b.title_en && <div className="t-en">{b.title_en}</div>}
          <div className="meta">
            {(b.size_bytes / 1024 / 1024).toFixed(1)} MB — tap to download
            {progress !== null && ` (${Math.round(progress * 100)}%)`}
          </div>
        </div>
      ))}
    </div>
  );
}
