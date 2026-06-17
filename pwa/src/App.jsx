import React, { useCallback, useEffect, useState } from "react";
import { AuthGate } from "./lib/portfolioAuth.jsx";
import { fetchBundleCatalog, downloadBundleWithAudio } from "./api.js";
import { listStoredBundles, loadBundle } from "./opfs.js";
import { openBundle } from "./db.js";
import ReaderView from "./reader/ReaderView.jsx";
import ReviewView from "./review/ReviewView.jsx";
import SettingsView from "./SettingsView.jsx";
import IngestView from "./IngestView.jsx";
import LibraryCard from "./LibraryCard.jsx";

function bundleMetaLine(b, prefix) {
  const parts = [prefix];
  if (b?.counts?.paragraph) {
    parts.push(`${b.counts.paragraph / 2 | 0} aligned pairs`);
  }
  if (b?.has_audio) parts.push("audio");
  const mb = ((b?.size_bytes || 0) / 1024 / 1024).toFixed(1);
  parts.push(`${mb} MB text`);
  if (b?.has_audio) {
    parts.push(`+ ${(b.audio_size_bytes / 1024 / 1024).toFixed(1)} MB audio`);
  }
  return parts.join(" · ");
}

function AppInner() {
  const [stored, setStored] = useState([]);
  const [catalog, setCatalog] = useState([]);
  const [serverError, setServerError] = useState(null);
  const [progress, setProgress] = useState(null);
  const [open, setOpen] = useState(null);
  const [view, setView] = useState("library");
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
      await downloadBundleWithAudio(id, setProgress);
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

  if (view === "ingest") {
    return (
      <IngestView
        onCancel={() => setView("library")}
        onComplete={async (bundleId) => {
          setView("library");
          await download(bundleId);
        }}
      />
    );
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
  const catalogById = Object.fromEntries(catalog.map((b) => [b.id, b]));

  return (
    <div className="library">
      <header className="appbar library-appbar">
        <h1>Parallel Reader</h1>
        {!serverError && (
          <button type="button" onClick={() => setView("ingest")} aria-label="add book">
            + add
          </button>
        )}
        <button type="button" onClick={() => setView("review")} aria-label="review">
          review
        </button>
        <button type="button" onClick={() => setView("settings")} aria-label="settings">
          ⚙
        </button>
      </header>
      {error && (
        <div className="status error" role="alert" onClick={() => setError(null)}>
          {error}
        </div>
      )}

      <section className="library-section">
        <h2 className="library-section__title">On this device</h2>
        {stored.length === 0 && (
          <div className="status">No bundles stored yet.</div>
        )}
        {stored.map((id) => {
          const remote = catalogById[id];
          return (
            <LibraryCard
              key={id}
              titleJp={remote?.title_jp || id}
              titleEn={remote?.title_en}
              meta={remote
                ? bundleMetaLine(remote, "stored offline — tap to read")
                : "stored offline — tap to read"}
              onOpen={() => openStored(id)}
              action={remote ? () => download(id) : null}
              actionLabel="sync + audio"
              actionDisabled={progress !== null}
              progress={progress}
            />
          );
        })}
      </section>

      <section className="library-section">
        <h2 className="library-section__title">On the server</h2>
        {serverError && <div className="status">{serverError}</div>}
        {downloadable.length === 0 && !serverError && (
          <div className="status">All server bundles are on this device.</div>
        )}
        {downloadable.map((b) => (
          <LibraryCard
            key={b.id}
            titleJp={b.title_jp || b.id}
            titleEn={b.title_en}
            meta={bundleMetaLine(b, "tap to download")}
            onOpen={() => download(b.id)}
            progress={progress}
          />
        ))}
      </section>
    </div>
  );
}

export default function App() {
  return (
    <AuthGate title="Gyōkan" tagline="JP⇄EN parallel reader — sign in to sync your library.">
      <AppInner />
    </AuthGate>
  );
}
