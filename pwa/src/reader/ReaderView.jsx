import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import LookupSheet from "./LookupSheet.jsx";
import FocusSheet from "./FocusSheet.jsx";
import AudioBar from "./AudioBar.jsx";
import ParagraphChunk from "./ParagraphChunk.jsx";
import ReaderMenu from "./ReaderMenu.jsx";
import Pager from "./Pager.jsx";
import {
  layoutClass,
  readingUnitsForChapter,
  unitEnText,
  unitJpText,
} from "../alignedBlocks.js";
import {
  resolveParagraphPlayback,
  speakSentencesViaEdge,
  speakViaEdge,
  stopAllSpeech,
} from "../audio/playSpeech.js";
import { splitTextIntoSentences } from "./sentences.js";
import { takeSpeakGate } from "../audio/speakGate.js";
import { segmentFor } from "../audio/segments.js";
import {
  getVoicePrefs,
  KEYS as VOICE_KEYS,
  setPreferOffline,
  setVoicePref,
} from "../audio/voicePrefs.js";
import {
  getViewPrefs,
  GRANULARITIES,
  isSingleLanguage,
  KEYS as VIEW_KEYS,
  setViewPref,
  swapSingleLanguage,
} from "../viewPrefs.js";

const AUDIO_FAIL = "Could not play audio — check Settings → API address.";

export default function ReaderView({ bundle, bundleId, onClose }) {
  const meta = useMemo(() => bundle.meta(), [bundle]);
  const chapters = useMemo(() => bundle.chapters(), [bundle]);
  const posKey = `pr-pos-${bundleId}`;
  const initialPrefs = useRef(getViewPrefs());

  const [menuOpen, setMenuOpen] = useState(false);
  const [chapterIdx, setChapterIdx] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(posKey) || "null");
      return saved?.chapterIdx ?? 0;
    } catch { return 0; }
  });
  const [layout, setLayout] = useState(initialPrefs.current.layout);
  const [granularity, setGranularity] = useState(initialPrefs.current.granularity);
  const [flipped, setFlipped] = useState(initialPrefs.current.flipped);
  const [mode, setMode] = useState(initialPrefs.current.scriptMode);
  const [density, setDensity] = useState(initialPrefs.current.density);

  const [lookup, setLookup] = useState(null);
  const [focus, setFocus] = useState(null);
  const [selectedKey, setSelectedKey] = useState(null);
  const [playing, setPlaying] = useState(null);
  const [speaking, setSpeaking] = useState(false);
  const [speakingUnitId, setSpeakingUnitId] = useState(null);
  const [voicePrefs, setVoicePrefsState] = useState(() => getVoicePrefs());
  const [speakHint, setSpeakHint] = useState(null);

  const chapter = chapters[chapterIdx];
  const units = useMemo(
    () => (chapter ? readingUnitsForChapter(bundle, chapter.id, granularity) : []),
    [bundle, chapter, granularity],
  );
  const segments = useMemo(
    () => (chapter ? bundle.audioSegments(chapter.id) : []),
    [bundle, chapter],
  );

  // Persisted view-pref setters.
  const updateLayout = useCallback((v) => {
    setLayout(v); setViewPref(VIEW_KEYS.layout, v);
  }, []);
  const updateGranularity = useCallback((v) => {
    setGranularity(v); setViewPref(VIEW_KEYS.granularity, v);
  }, []);
  const updateFlipped = useCallback((v) => {
    setFlipped(v); setViewPref(VIEW_KEYS.flipped, v);
  }, []);
  const updateMode = useCallback((v) => {
    setMode(v); setViewPref(VIEW_KEYS.scriptMode, v);
  }, []);
  const updateDensity = useCallback((v) => {
    setDensity(v); setViewPref(VIEW_KEYS.density, v);
  }, []);

  useEffect(() => () => stopAllSpeech(), []);

  // Reading-position scroll persistence (continuous modes; page mode persists
  // its own page inside Pager).
  const restored = useRef(false);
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
    return () => { clearTimeout(t); window.removeEventListener("scroll", onScroll); };
  }, [chapterIdx, posKey]);

  const handleVoicePrefsChange = useCallback((next) => {
    setPreferOffline(next.preferOffline);
    setVoicePref(VOICE_KEYS.edgeEn, next.edgeEn);
    setVoicePref(VOICE_KEYS.edgeJp, next.edgeJp);
    setVoicePref(VOICE_KEYS.offlineEn, next.offlineEn);
    setVoicePref(VOICE_KEYS.offlineJp, next.offlineJp);
    setVoicePrefsState(next);
  }, []);

  const resetSpeech = useCallback(() => {
    stopAllSpeech();
    setSpeaking(false);
    setSpeakingUnitId(null);
    setPlaying(null);
  }, []);

  // Speak a whole side of a unit — always per sentence, in that side's language.
  const handleSpeakSide = useCallback(async (unit, lang) => {
    if (!takeSpeakGate()) return;
    setSpeakHint(null);
    resetSpeech();
    const text = lang === "jp" ? unitJpText(unit) : unitEnText(unit);
    const paragraphId = lang === "jp"
      ? unit.jp?.paragraphId
      : unit.en?.paragraphIds?.[0];
    if (!text || paragraphId == null) return;
    const prefs = getVoicePrefs();
    const r = resolveParagraphPlayback(segments, paragraphId, lang, text, prefs);
    if (!r) {
      setSpeakHint("No audio for this line — download a bundle with audio or enable online voices.");
      return;
    }
    if (r.kind === "segment") {
      setPlaying(r.segment);
      setSpeakingUnitId(unit.id);
      return;
    }
    const sentences = splitTextIntoSentences(text, lang);
    setSpeaking(true);
    setSpeakingUnitId(unit.id);
    const ok = await speakSentencesViaEdge(sentences, {
      lang,
      onEnd: () => { setSpeaking(false); setSpeakingUnitId(null); },
    });
    if (!ok) {
      const seg = segmentFor(segments, paragraphId, lang);
      if (seg) {
        setSpeaking(false);
        setPlaying(seg);
        setSpeakingUnitId(unit.id);
      } else {
        setSpeaking(false);
        setSpeakingUnitId(null);
        setSpeakHint(AUDIO_FAIL);
      }
    }
  }, [segments, resetSpeech]);

  // Speak a single word/token in its own language.
  const speakWord = useCallback((token, lang) => {
    if (!token || !takeSpeakGate()) return;
    setSpeakHint(null);
    resetSpeech();
    setSpeaking(true);
    speakViaEdge(token.surface || token.lemma, {
      lang,
      onEnd: () => setSpeaking(false),
    }).then((ok) => {
      if (!ok) { setSpeaking(false); setSpeakHint(AUDIO_FAIL); }
    });
  }, [resetSpeech]);

  // Tap a word: first tap selects + looks up (non-modal, no page dim); tapping
  // the selected word again — or the 🔊 in the sheet — speaks just that word.
  const handleWord = useCallback((key, token, paragraphId, lang) => {
    if (key === selectedKey) {
      speakWord(token, lang);
    } else {
      setSelectedKey(key);
      setLookup({ token, paragraphId, lang });
    }
  }, [selectedKey, speakWord]);

  const playingUnitId = speakingUnitId ?? (playing?.paragraph_id != null
    ? units.find((u) =>
        u.jp?.paragraphId === playing.paragraph_id ||
        u.en?.paragraphIds?.includes(playing.paragraph_id))?.id
    : null);

  const renderUnit = useCallback((unit) => (
    <ParagraphChunk
      key={unit.id}
      unit={unit}
      layout={layout}
      flipped={flipped}
      mode={mode}
      density={density}
      highlighted={playingUnitId === unit.id}
      selectedKey={selectedKey}
      onWord={handleWord}
      onSpeakSide={handleSpeakSide}
      onAsk={(paragraphId) => setFocus(paragraphId)}
    />
  ), [layout, flipped, mode, density, playingUnitId, selectedKey,
      handleWord, handleSpeakSide]);

  if (!chapter) return <div className="status">Empty bundle.</div>;

  const single = isSingleLanguage(layout);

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
        {single ? (
          <button
            type="button"
            className="reader-swap"
            aria-label={`Switch to ${layout === "jp" ? "English" : "Japanese"}`}
            title={`Switch to ${layout === "jp" ? "English" : "Japanese"}`}
            onClick={() => updateLayout(swapSingleLanguage(layout))}
          >
            {layout === "jp" ? "🇯🇵" : "🇬🇧"}
          </button>
        ) : (
          <button
            type="button"
            className="reader-flip"
            aria-label="Flip Japanese / English order"
            title="Flip Japanese / English order"
            onClick={() => updateFlipped(!flipped)}
          >
            ⇅
          </button>
        )}
        <button type="button" className="menu-btn" aria-label="reading options"
                onClick={() => setMenuOpen(true)}>☰</button>
      </header>

      <div className="reader-toolbar" role="group" aria-label="Show as">
        {GRANULARITIES.map((g) => (
          <button
            key={g.id}
            type="button"
            className={`seg${granularity === g.id ? " seg--active" : ""}`}
            data-testid={`gran-${g.id}`}
            onClick={() => updateGranularity(g.id)}
          >
            {g.label}
          </button>
        ))}
      </div>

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

      {granularity === "page" ? (
        <Pager
          units={units}
          renderUnit={renderUnit}
          reflowKey={`${layout}|${flipped}|${mode}|${density}|${chapterIdx}`}
          storageKey={`pr-page-${bundleId}-${chapterIdx}`}
        />
      ) : (
        <div className="para-stream">
          {units.map((unit) => renderUnit(unit))}
        </div>
      )}

      {(segments.length > 0 || speaking || playing) && (
        <AudioBar
          bundleId={bundleId}
          bundle={bundle}
          segments={segments}
          playing={playing}
          speaking={speaking}
          onSpeakingStop={() => { stopAllSpeech(); setSpeaking(false); setSpeakingUnitId(null); }}
          onPlayingChange={(seg) => {
            stopAllSpeech();
            setSpeaking(false);
            setSpeakingUnitId(seg ? speakingUnitId : null);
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
        onLayout={updateLayout}
        granularity={granularity}
        onGranularity={updateGranularity}
        flipped={flipped}
        onFlip={updateFlipped}
        chapterIdx={chapterIdx}
        chapters={chapters}
        onChapter={setChapterIdx}
        mode={mode}
        onMode={updateMode}
        density={density}
        onDensity={updateDensity}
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
          onSpeak={() => speakWord(lookup.token, lookup.lang)}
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
