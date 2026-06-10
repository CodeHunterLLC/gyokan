import React, { useEffect, useMemo, useState } from "react";
import Paragraph from "./Paragraph.jsx";
import LookupSheet from "./LookupSheet.jsx";
import FocusSheet from "./FocusSheet.jsx";
import { SCRIPT_MODES, FURIGANA_DENSITY } from "../script.js";

export default function ReaderView({ bundle, bundleId, onClose }) {
  const meta = useMemo(() => bundle.meta(), [bundle]);
  const chapters = useMemo(() => bundle.chapters(), [bundle]);
  const [chapterIdx, setChapterIdx] = useState(0);
  const [mode, setMode] = useState("furigana");
  const [density, setDensity] = useState("all");
  const [lookup, setLookup] = useState(null);   // { token, paragraphId }
  const [focus, setFocus] = useState(null);     // paragraphId

  const chapter = chapters[chapterIdx];
  const paragraphs = useMemo(
    () => (chapter ? bundle.paragraphs(chapter.id, "jp") : []),
    [bundle, chapter]
  );

  useEffect(() => { window.scrollTo(0, 0); }, [chapterIdx]);

  if (!chapter) return <div className="status">Empty bundle.</div>;

  return (
    <div className="reader">
      <header className="appbar">
        <button onClick={onClose} aria-label="back">←</button>
        <h1>{meta?.title_jp || "Untitled"}</h1>
      </header>
      <div className="toolbar">
        <select value={chapterIdx} aria-label="chapter"
                onChange={(e) => setChapterIdx(Number(e.target.value))}>
          {chapters.map((c, i) => (
            <option key={c.id} value={i}>{c.title_jp || c.title_en || `Chapter ${i + 1}`}</option>
          ))}
        </select>
        <select value={mode} aria-label="script mode"
                onChange={(e) => setMode(e.target.value)}>
          {SCRIPT_MODES.map((m) => <option key={m} value={m}>{m}</option>)}
        </select>
        {mode === "furigana" && (
          <select value={density} aria-label="furigana density"
                  onChange={(e) => setDensity(e.target.value)}>
            {FURIGANA_DENSITY.map((d) => <option key={d} value={d}>furigana: {d}</option>)}
          </select>
        )}
      </div>
      <h2>{chapter.title_jp || chapter.title_en}</h2>
      {paragraphs.map((p) => (
        <Paragraph
          key={p.id}
          tokens={bundle.tokens(p.id)}
          mode={mode}
          density={density}
          onTapToken={(token) => setLookup({ token, paragraphId: p.id })}
          onLongPress={() => setFocus(p.id)}
        />
      ))}
      <div className="chapter-nav">
        <button disabled={chapterIdx === 0}
                onClick={() => setChapterIdx(chapterIdx - 1)}>← prev</button>
        <button disabled={chapterIdx >= chapters.length - 1}
                onClick={() => setChapterIdx(chapterIdx + 1)}>next →</button>
      </div>
      {lookup && (
        <LookupSheet
          token={lookup.token}
          paragraphId={lookup.paragraphId}
          bundle={bundle}
          onClose={() => setLookup(null)}
        />
      )}
      {focus && (
        <FocusSheet
          bundleId={bundleId}
          bundle={bundle}
          paragraphId={focus}
          onClose={() => setFocus(null)}
        />
      )}
    </div>
  );
}
