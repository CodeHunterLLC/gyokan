import React, { useEffect, useRef, useState } from "react";
import { SPEEDS, counterpartSegment, nextSegment, paragraphAt,
         segmentFor, wordIndexAt } from "../audio/segments.js";
import { audioUrl, streamingUrl } from "../audio/store.js";

// Audio player (SPEC §6): per-paragraph + continuous play, karaoke highlight
// callbacks, mid-playback language toggle, 0.5×–2× speed.
// HOST-VERIFY: written against stub-generated packs; check seek precision on
// real m4b (m4a seeking is keyframe-quantized on some mobile browsers).
export default function AudioBar({ bundleId, bundle, segments, playing,
                                   onPlayingChange, onHighlight }) {
  const audioRef = useRef(null);
  const urlRef = useRef(null);           // current object URL (revoke on swap)
  const [speed, setSpeed] = useState(1.0);
  const [lang, setLang] = useState(playing?.lang ?? "jp");
  const seg = playing;                   // {paragraph_id, lang, file_ref, ...}

  async function loadAndPlay(s, seekMs) {
    const audio = audioRef.current;
    if (!audio || !s) return;
    const local = await audioUrl(bundleId, s.file_ref);
    const url = local ?? streamingUrl(bundleId, s.file_ref);
    if (urlRef.current && urlRef.current !== url) {
      URL.revokeObjectURL(urlRef.current);
    }
    urlRef.current = local;
    if (audio.dataset.fileRef !== s.file_ref) {
      audio.src = url;
      audio.dataset.fileRef = s.file_ref;
    }
    audio.currentTime = (seekMs ?? s.start_ms) / 1000;
    audio.playbackRate = speed;
    await audio.play().catch(() => onPlayingChange(null));
  }

  useEffect(() => {
    if (seg) {
      setLang(seg.lang);
      loadAndPlay(seg);
    } else if (audioRef.current) {
      audioRef.current.pause();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seg]);

  useEffect(() => {
    if (audioRef.current) audioRef.current.playbackRate = speed;
  }, [speed]);

  function onTime() {
    const audio = audioRef.current;
    if (!audio || !seg) return;
    const tMs = audio.currentTime * 1000;
    if (seg.source === "m4b") {
      // shared file: highlight follows the timeline across paragraphs
      const pid = paragraphAt(
        segments.filter((s) => s.lang === seg.lang), tMs) ?? seg.paragraph_id;
      const row = segmentFor(segments, pid, seg.lang);
      const words = row?.words_json ? JSON.parse(row.words_json) : null;
      onHighlight({ paragraphId: pid, wordIndex: wordIndexAt(words, tMs) });
      if (tMs >= seg.end_ms) {
        const nxt = nextSegment(segments, seg);
        if (nxt) onPlayingChange(nxt);
        else onPlayingChange(null);
      }
    } else {
      onHighlight({ paragraphId: seg.paragraph_id, wordIndex: -1 });
    }
  }

  function onEnded() {
    const nxt = nextSegment(segments, seg);
    if (nxt) onPlayingChange(nxt);          // continuous play across clips
    else {
      onHighlight(null);
      onPlayingChange(null);
    }
  }

  function toggleLang() {
    if (!seg) return;
    const want = lang === "jp" ? "en" : "jp";
    const rows = bundle.alignmentForParagraph(seg.paragraph_id);
    const other = counterpartSegment(rows, segments, seg.paragraph_id, want);
    if (other) {
      setLang(want);
      onPlayingChange(other);               // same aligned paragraph, other voice
    }
  }

  return (
    <div className="audiobar" data-testid="audiobar">
      <audio ref={audioRef} onTimeUpdate={onTime} onEnded={onEnded} />
      <button onClick={() => (seg ? onPlayingChange(null) : null)}
              disabled={!seg} aria-label="stop">
        {seg ? "⏸" : "▶"}
      </button>
      <button onClick={toggleLang} disabled={!seg} aria-label="language toggle">
        {lang === "jp" ? "JP→EN" : "EN→JP"}
      </button>
      <select value={speed} aria-label="speed"
              onChange={(e) => setSpeed(Number(e.target.value))}>
        {SPEEDS.map((s) => <option key={s} value={s}>{s}×</option>)}
      </select>
    </div>
  );
}
