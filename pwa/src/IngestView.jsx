import React, { useEffect, useRef, useState } from "react";
import { pollIngest, uploadIngest } from "./api.js";

/** Upload JP+EN EPUBs → server compiles (with audio) → onComplete(bundleId). */
export default function IngestView({ onComplete, onCancel }) {
  const [output, setOutput] = useState("");
  const [jpFile, setJpFile] = useState(null);
  const [enFile, setEnFile] = useState(null);
  const [m4bFile, setM4bFile] = useState(null);
  const [job, setJob] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const pollRef = useRef(null);

  useEffect(() => () => {
    if (pollRef.current) clearInterval(pollRef.current);
  }, []);

  async function start() {
    if (!jpFile || !enFile || !output.trim()) {
      setError("Need a name plus JP and EN EPUB files.");
      return;
    }
    setError(null);
    setBusy(true);
    try {
      const res = await uploadIngest({
        output: output.trim(),
        jp: jpFile,
        en: enFile,
        en_audiobook: m4bFile,
      });
      setJob(res);
      pollRef.current = setInterval(async () => {
        try {
          const st = await pollIngest(res.job_id);
          setJob(st);
          if (st.status === "done") {
            clearInterval(pollRef.current);
            pollRef.current = null;
            setBusy(false);
            onComplete(st.bundle_id || res.bundle_id);
          } else if (st.status === "failed") {
            clearInterval(pollRef.current);
            pollRef.current = null;
            setBusy(false);
            setError(st.detail || "Compile failed");
          }
        } catch (e) {
          clearInterval(pollRef.current);
          pollRef.current = null;
          setBusy(false);
          setError(e.message);
        }
      }, 1500);
    } catch (e) {
      setBusy(false);
      setError(e.message);
    }
  }

  return (
    <div className="ingest-panel">
      <header className="appbar">
        <button onClick={onCancel} aria-label="back">←</button>
        <h1>Add a book</h1>
      </header>
      <section className="settings-block">
        <p className="status">
          Upload your owned <b>Japanese EPUB</b> and <b>English EPUB</b> for the
          same title. The server aligns paragraphs, generates audio, and builds
          one bundle — both languages visible side by side in the reader.
        </p>
        <label>Book id / filename slug
          <input value={output} placeholder="my-novel"
                 onChange={(e) => setOutput(e.target.value)} />
        </label>
        <label>Japanese EPUB
          <input type="file" accept=".epub,application/epub+zip"
                 onChange={(e) => setJpFile(e.target.files?.[0] || null)} />
        </label>
        <label>English EPUB
          <input type="file" accept=".epub,application/epub+zip"
                 onChange={(e) => setEnFile(e.target.files?.[0] || null)} />
        </label>
        <label>English audiobook (optional m4b/mp3 — WhisperX align)
          <input type="file" accept=".m4b,.m4a,.mp3,audio/*"
                 onChange={(e) => setM4bFile(e.target.files?.[0] || null)} />
        </label>
        {error && <div className="status error">{error}</div>}
        {job && (
          <div className="status" data-testid="ingest-status">
            {job.status}
            {job.log?.length > 0 && (
              <pre className="ingest-log">{job.log.slice(-3).join("\n")}</pre>
            )}
          </div>
        )}
        <button disabled={busy} onClick={start}>
          {busy ? "Compiling on server…" : "Upload & compile"}
        </button>
      </section>
    </div>
  );
}
