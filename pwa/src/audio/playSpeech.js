import { segmentFor } from "./segments.js";
import { apiBase, apiUrl } from "../api.js";
import { getPlaybackSpeed } from "./playbackSpeed.js";
import { getVoicePrefs } from "./voicePrefs.js";

/** Stop browser speech synthesis (legacy fallback). */
export function stopBrowserSpeech() {
  if (typeof speechSynthesis !== "undefined") {
    speechSynthesis.cancel();
  }
}

let edgeAudio = null;
let edgeObjectUrl = null;

/** Stop in-flight Edge TTS playback. */
export function stopEdgeSpeech() {
  if (edgeAudio) {
    edgeAudio.pause();
    edgeAudio = null;
  }
  if (edgeObjectUrl) {
    URL.revokeObjectURL(edgeObjectUrl);
    edgeObjectUrl = null;
  }
}

function fetchTimeout(ms) {
  if (typeof AbortSignal !== "undefined" && AbortSignal.timeout) {
    return AbortSignal.timeout(ms);
  }
  const ctrl = new AbortController();
  setTimeout(() => ctrl.abort(), ms);
  return ctrl.signal;
}

/** Apply speed to in-flight Edge audio (audiobar speed changes). */
export function setEdgePlaybackRate(rate) {
  if (edgeAudio) edgeAudio.playbackRate = rate;
}

/** Speak via POST /tts (Edge neural voices — works for EN and JP). */
export async function speakViaEdge(text, { voice, lang, rate, onEnd } = {}) {
  const base = apiBase();
  if (!text?.trim() || !base) {
    onEnd?.();
    return false;
  }
  stopEdgeSpeech();
  stopBrowserSpeech();
  const prefs = getVoicePrefs();
  let voiceName = voice;
  if (!voiceName) {
    voiceName = lang === "jp" ? prefs.edgeJp : prefs.edgeEn;
  }
  try {
    const res = await fetch(apiUrl("/tts"), {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ text: text.trim(), voice: voiceName }),
      signal: fetchTimeout(20000),
    });
    if (!res.ok || res.status === 204) {
      onEnd?.();
      return false;
    }
    const blob = await res.blob();
    if (!blob.size) {
      onEnd?.();
      return false;
    }
    edgeObjectUrl = URL.createObjectURL(blob);
    edgeAudio = new Audio(edgeObjectUrl);
    edgeAudio.playbackRate = rate ?? getPlaybackSpeed();
    edgeAudio.onended = () => {
      stopEdgeSpeech();
      onEnd?.();
    };
    edgeAudio.onerror = () => {
      stopEdgeSpeech();
      onEnd?.();
    };
    await edgeAudio.play();
    return true;
  } catch {
    stopEdgeSpeech();
    onEnd?.();
    return false;
  }
}

/** Stop all runtime speech (browser + Edge proxy). */
export function stopAllSpeech() {
  stopBrowserSpeech();
  stopEdgeSpeech();
}

/**
 * Resolve playback: bundled clips vs Edge TTS based on user preference.
 * @returns {{ kind: 'segment', segment } | { kind: 'edge', lang, text } | null}
 */
export function resolveParagraphPlayback(segments, paragraphId, lang, text, prefs) {
  const p = prefs ?? getVoicePrefs();
  const seg = segmentFor(segments, paragraphId, lang);
  const canEdge = Boolean(text?.trim()) && Boolean(apiBase());

  if (p.preferOffline) {
    if (seg) return { kind: "segment", segment: seg };
    if (canEdge) return { kind: "edge", lang, text };
    return null;
  }
  if (canEdge) return { kind: "edge", lang, text };
  if (seg) return { kind: "segment", segment: seg };
  return null;
}

export function playSegment(segment) {
  return { kind: "segment", segment };
}
