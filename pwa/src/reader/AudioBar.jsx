import React, { useEffect, useRef, useState } from "react";
import { counterpartSegment, nextSegment, paragraphAt,
         segmentFor } from "../audio/segments.js";
import { getPlaybackSpeed, setPlaybackSpeed, SPEEDS } from "../audio/playbackSpeed.js";
import { audioUrl, streamingUrl } from "../audio/store.js";
import { setEdgePlaybackRate, stopAllSpeech } from "../audio/playSpeech.js";

export default function AudioBar({ bundleId, bundle, segments, playing, speaking,
                                   onPlayingChange, onSpeakingStop }) {
  const audioRef = useRef(null);
  const urlRef = useRef(null);
  const [speed, setSpeed] = useState(() => getPlaybackSpeed());
  const [lang, setLang] = useState(playing?.lang ?? "jp");
  const seg = playing;

  function applySpeed(rate) {
    setPlaybackSpeed(rate);
    setEdgePlaybackRate(rate);
    if (audioRef.current) audioRef.current.playbackRate = rate;
  }

  async function loadAndPlay(s, seekMs) {
    const audio = audioRef.current;
    if (!audio || !s) return;
    stopAllSpeech();
    onSpeakingStop?.();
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
    } else if (audioRef.current && !speaking) {
      audioRef.current.pause();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seg]);

  useEffect(() => {
    applySpeed(speed);
  }, [speed]);

  function onTime() {
    const audio = audioRef.current;
    if (!audio || !seg) return;
    const tMs = audio.currentTime * 1000;
    if (seg.source === "m4b") {
      const pid = paragraphAt(
        segments.filter((s) => s.lang === seg.lang), tMs) ?? seg.paragraph_id;
      const row = segmentFor(segments, pid, seg.lang);
      if (tMs >= seg.end_ms) {
        const nxt = nextSegment(segments, seg);
        if (nxt) onPlayingChange(nxt);
        else onPlayingChange(null);
      }
      void row;
    }
  }

  function onEnded() {
    const nxt = nextSegment(segments, seg);
    if (nxt) onPlayingChange(nxt);
    else onPlayingChange(null);
  }

  function stopAll() {
    stopAllSpeech();
    onSpeakingStop?.();
    onPlayingChange(null);
  }

  function toggleLang() {
    if (!seg) return;
    const want = lang === "jp" ? "en" : "jp";
    const rows = bundle.alignmentForParagraph(seg.paragraph_id);
    const other = counterpartSegment(rows, segments, seg.paragraph_id, want);
    if (other) {
      setLang(want);
      onPlayingChange(other);
    }
  }

  const active = seg || speaking;

  return (
    <div className="audiobar" data-testid="audiobar">
      <audio ref={audioRef} onTimeUpdate={onTime} onEnded={onEnded} />
      <button type="button" onClick={stopAll} disabled={!active} aria-label="stop">
        {active ? "⏸" : "▶"}
      </button>
      <button type="button" onClick={toggleLang} disabled={!seg} aria-label="language toggle">
        {lang === "jp" ? "⇄ EN" : "⇄ JP"}
      </button>
      <select value={speed} aria-label="speed"
              onChange={(e) => setSpeed(Number(e.target.value))}>
        {SPEEDS.map((s) => <option key={s} value={s}>{s}×</option>)}
      </select>
      {speaking && !seg && (
        <span className="audiobar__status">Edge voice</span>
      )}
    </div>
  );
}
