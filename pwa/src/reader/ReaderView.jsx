import React, { useEffect, useMemo, useState } from "react";
import Paragraph from "./Paragraph.jsx";
import LookupSheet from "./LookupSheet.jsx";
import FocusSheet from "./FocusSheet.jsx";
import AudioBar from "./AudioBar.jsx";
import { segmentFor } from "../audio/segments.js";
import { SCRIPT_MODES, FURIGANA_DENSITY } from "../script.js";

export default function ReaderView({ bundle, bundleId, onClose }) {
  const meta = useMemo(() => bundle.meta(), [bundle]);
  const chapters = useMemo(() => bundle.chapters(), [bundle]);
  const posKey = `pr-pos-${bundleId}`;
  const [chapterIdx, setChapterIdx] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(posKey) || "null");
      return saved?.chapterIdx ?? 0;
    } catch { return 0; }
  });
  const [mode, setMode] = useState("furigana");
  const [density, setDensity] = useState("all");
  const [lookup, setLookup] = useState(null);   // { token, paragraphId }
  const [focus, setFocus] = useState(null);     // paragraphId
  const [playing, setPlaying] = useState(null); // audio_segment row
  const [highlight, setHighlight] = useState(null); // {paragraphId, wordIndex}

  const chapter = chapters[chapterIdx];
  const paragraphs = useMemo(
    () => (chapter ? bundle.paragraphs(chapter.id, "jp") : []),
    [bundle, chapter]
  );
  const segments = useMemo(
    () => (chapter ? bundle.audioSegments(chapter.id) : []),
    [bundle, chapter]
  );

  // restore + persist reading position (SPEC §5: device-local)
  const restored = React.useRef(false);
  useEffect(() => {
    let y = 0;
    if (!restored.current) {
      restored.current = true;
      try {
        const saved = JSON.parse(localStorage.getItem(posKey) || "null");
        if (saved?.chapterIdx === chapterIdx) y = saved.scrollY || 0;
      } catch { /* ignore */ }
    }
    window.scrollTo(0, y);
  }, [chapterIdx, posKey]);

  useEffect(() => {
    let t = null;
    function onScroll() {
      clearTimeout(t);
      t = setTimeout(() => {
        localStorage.setItem(posKey, JSON.stringify(
          { chapterIdx, scrollY: window.scrollY }));
      }, 300);
    }
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => {
      clearTimeout(t);
      window.removeEventListener("scroll", onScroll);
    };
  }, [chapterIdx, posKey]);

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
          highlighted={highlight?.paragraphId === p.id}
          playable={!!segmentFor(segments, p.id, "jp")}
          onPlay={() => setPlaying(segmentFor(segments, p.id, "jp"))}
        />
      ))}
      {segments.length > 0 && (
        <AudioBar
          bundleId={bundleId}
          bundle={bundle}
          segments={segments}
          playing={playing}
          onPlayingChange={setPlaying}
          onHighlight={setHighlight}
        />
      )}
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
          bundleId={bundleId}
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
