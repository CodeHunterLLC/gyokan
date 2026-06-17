import React, { useCallback, useEffect, useMemo, useState } from "react";
import LookupSheet from "./LookupSheet.jsx";
import FocusSheet from "./FocusSheet.jsx";
import AudioBar from "./AudioBar.jsx";
import ParagraphChunk from "./ParagraphChunk.jsx";
import ReaderMenu from "./ReaderMenu.jsx";
import {
  layoutClass,
  paragraphChunksForChapter,
} from "../alignedBlocks.js";
import {
  resolveParagraphPlayback,
  speakViaEdge,
  stopAllSpeech,
} from "../audio/playSpeech.js";
import { takeSpeakGate } from "../audio/speakGate.js";
import { segmentFor } from "../audio/segments.js";
import {
  getVoicePrefs,
  KEYS as VOICE_KEYS,
  setPreferOffline,
  setVoicePref,
} from "../audio/voicePrefs.js";

const LAYOUT_KEY = "pr-reader-layout";

export default function ReaderView({ bundle, bundleId, onClose }) {
  const meta = useMemo(() => bundle.meta(), [bundle]);
  const chapters = useMemo(() => bundle.chapters(), [bundle]);
  const posKey = `pr-pos-${bundleId}`;
  const [menuOpen, setMenuOpen] = useState(false);
  const [chapterIdx, setChapterIdx] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(posKey) || "null");
      return saved?.chapterIdx ?? 0;
    } catch { return 0; }
  });
  const [layout, setLayout] = useState(() =>
    localStorage.getItem(LAYOUT_KEY) || "parallel");
  const [mode, setMode] = useState("furigana");
  const [density, setDensity] = useState("all");
  const [lookup, setLookup] = useState(null);
  const [focus, setFocus] = useState(null);
  const [playing, setPlaying] = useState(null);
  const [speaking, setSpeaking] = useState(false);
  const [speakingChunkId, setSpeakingChunkId] = useState(null);
  const [voicePrefs, setVoicePrefsState] = useState(() => getVoicePrefs());
  const [speakHint, setSpeakHint] = useState(null);

  const chapter = chapters[chapterIdx];
  const chunks = useMemo(
    () => (chapter ? paragraphChunksForChapter(bundle, chapter.id) : []),
    [bundle, chapter],
  );
  const segments = useMemo(
    () => (chapter ? bundle.audioSegments(chapter.id) : []),
    [bundle, chapter],
  );

  useEffect(() => {
    localStorage.setItem(LAYOUT_KEY, layout);
  }, [layout]);

  useEffect(() => () => stopAllSpeech(), []);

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

  const handleVoicePrefsChange = useCallback((next) => {
    setPreferOffline(next.preferOffline);
    setVoicePref(VOICE_KEYS.edgeEn, next.edgeEn);
    setVoicePref(VOICE_KEYS.edgeJp, next.edgeJp);
    setVoicePref(VOICE_KEYS.offlineEn, next.offlineEn);
    setVoicePref(VOICE_KEYS.offlineJp, next.offlineJp);
    setVoicePrefsState(next);
  }, []);

  const handleSpeak = useCallback((chunk, lang) => {
    if (!takeSpeakGate()) return;
    setSpeakHint(null);

    stopAllSpeech();
    setSpeaking(false);
    setSpeakingChunkId(null);
    setPlaying(null);

    const prefs = getVoicePrefs();

    const playResolved = async (targetLang, paragraphId, text) => {
      const r = resolveParagraphPlayback(segments, paragraphId, targetLang, text, prefs);
      if (r?.kind === "segment") {
        setPlaying(r.segment);
        setSpeakingChunkId(chunk.id);
        return true;
      }
      if (r?.kind === "edge") {
        setSpeaking(true);
        setSpeakingChunkId(chunk.id);
        const ok = await speakViaEdge(r.text, {
          lang: targetLang,
          onEnd: () => {
            setSpeaking(false);
            setSpeakingChunkId(null);
          },
        });
        if (!ok) {
          const seg = segmentFor(segments, paragraphId, targetLang);
          if (seg) {
            setSpeaking(false);
            setPlaying(seg);
            setSpeakingChunkId(chunk.id);
            return true;
          }
          setSpeaking(false);
          setSpeakingChunkId(null);
          setSpeakHint("Could not play audio — check Settings → API address.");
        }
        return ok;
      }
      setSpeakHint("No audio for this line — download a bundle with audio or enable online voices.");
      return false;
    };

    if (lang === "jp" && layout !== "en" && chunk.jp) {
      playResolved("jp", chunk.jp.id, chunk.jp.text);
      return;
    }
    if (lang === "en" && layout !== "jp" && chunk.enParagraphs?.length) {
      const en = chunk.enParagraphs.map((p) => p.text).join(" ");
      const pid = chunk.primaryEnId ?? chunk.enParagraphs[0].id;
      playResolved("en", pid, en);
    }
  }, [layout, segments]);

  const playingChunkId = speakingChunkId ?? (playing?.paragraph_id
    ? chunks.find((c) =>
        c.jp?.id === playing.paragraph_id ||
        c.enParagraphs.some((p) => p.id === playing.paragraph_id))?.id
    : null);

  if (!chapter) return <div className="status">Empty bundle.</div>;

  return (
    <div className={`reader ${layoutClass(layout)}`}>
      <header className="appbar reader-appbar">
        <button type="button" onClick={onClose} aria-label="back">←</button>
        <div className="reader-headings">
          <div className="reader-title-jp">{meta?.title_jp || "Untitled"}</div>
          {meta?.title_en && (
            <div className="reader-title-en">{meta.title_en}</div>
          )}
        </div>
        <button type="button" className="menu-btn" aria-label="reading options"
                onClick={() => setMenuOpen(true)}>☰</button>
      </header>

      {speakHint && (
        <div className="status error" role="alert" onClick={() => setSpeakHint(null)}>
          {speakHint}
        </div>
      )}

      <div className="chapter-head">
        {chapter.title_jp && (
          <h2 className="chapter-head__jp">{chapter.title_jp}</h2>
        )}
        {chapter.title_en && chapter.title_en !== chapter.title_jp && (
          <p className="chapter-head__en">{chapter.title_en}</p>
        )}
      </div>

      <div className="para-stream">
        {chunks.map((chunk) => (
          <ParagraphChunk
            key={chunk.id}
            chunk={chunk}
            layout={layout}
            bundle={bundle}
            mode={mode}
            density={density}
            highlighted={playingChunkId === chunk.id}
            onLookup={(token, paragraphId) =>
              setLookup({ token, paragraphId })}
            onSpeak={handleSpeak}
            onAsk={(paragraphId) => setFocus(paragraphId)}
          />
        ))}
      </div>

      {(segments.length > 0 || speaking || playing) && (
        <AudioBar
          bundleId={bundleId}
          bundle={bundle}
          segments={segments}
          playing={playing}
          speaking={speaking}
          onSpeakingStop={() => { stopAllSpeech(); setSpeaking(false); }}
          onPlayingChange={(seg) => {
            stopAllSpeech();
            setSpeaking(false);
            setSpeakingChunkId(seg ? speakingChunkId : null);
            setPlaying(seg);
          }}
        />
      )}

      <div className="chapter-nav">
        <button type="button" disabled={chapterIdx === 0}
                onClick={() => setChapterIdx(chapterIdx - 1)}>← prev</button>
        <span className="chapter-nav__count">
          {chapterIdx + 1} / {chapters.length}
        </span>
        <button type="button" disabled={chapterIdx >= chapters.length - 1}
                onClick={() => setChapterIdx(chapterIdx + 1)}>next →</button>
      </div>

      <ReaderMenu
        open={menuOpen}
        onClose={() => setMenuOpen(false)}
        layout={layout}
        onLayout={setLayout}
        chapterIdx={chapterIdx}
        chapters={chapters}
        onChapter={setChapterIdx}
        mode={mode}
        onMode={setMode}
        density={density}
        onDensity={setDensity}
        showScriptOpts={layout !== "en"}
        voicePrefs={voicePrefs}
        onVoicePrefsChange={handleVoicePrefsChange}
      />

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
