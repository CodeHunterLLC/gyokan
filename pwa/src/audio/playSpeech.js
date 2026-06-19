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
let seqToken = 0;          // bumps on every stop; a running sequence aborts when stale

/** Stop only the <audio> element (internal — does NOT cancel a sequence). */
function stopEdgeAudio() {
  if (edgeAudio) {
    edgeAudio.pause();
    edgeAudio = null;
  }
  if (edgeObjectUrl) {
    URL.revokeObjectURL(edgeObjectUrl);
    edgeObjectUrl = null;
  }
}

/** Public stop: cancels any in-flight sequence AND current audio. */
export function stopEdgeSpeech() {
  seqToken += 1;
  stopEdgeAudio();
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

/** Resolve the Edge voice name for a language from saved prefs. */
function voiceForLang(lang, explicit) {
  if (explicit) return explicit;
  const prefs = getVoicePrefs();
  return lang === "jp" ? prefs.edgeJp : prefs.edgeEn;
}

/** Fetch one /tts clip and play it to completion. Resolves true on play. */
async function edgeFetchPlay(text, voiceName, rate, onEnd) {
  const t = (text || "").trim();
  if (!t) { onEnd?.(); return false; }
  stopEdgeAudio();
  stopBrowserSpeech();
  try {
    const res = await fetch(apiUrl("/tts"), {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ text: t, voice: voiceName }),
      signal: fetchTimeout(20000),
    });
    if (!res.ok || res.status === 204) { onEnd?.(); return false; }
    const blob = await res.blob();
    if (!blob.size) { onEnd?.(); return false; }
    edgeObjectUrl = URL.createObjectURL(blob);
    edgeAudio = new Audio(edgeObjectUrl);
    edgeAudio.playbackRate = rate ?? getPlaybackSpeed();
    edgeAudio.onended = () => { stopEdgeAudio(); onEnd?.(); };
    edgeAudio.onerror = () => { stopEdgeAudio(); onEnd?.(); };
    await edgeAudio.play();
    return true;
  } catch {
    stopEdgeAudio();
    onEnd?.();
    return false;
  }
}

/**
 * Speak a single piece of text via POST /tts (Edge neural voices).
 * Voice is chosen by `lang` (or explicit `voice`) — NEVER by screen position,
 * so flipping layout/orientation can't send text to the wrong-language voice.
 */
export async function speakViaEdge(text, { voice, lang, rate, onEnd } = {}) {
  if (!apiBase()) { onEnd?.(); return false; }
  stopEdgeSpeech();
  return edgeFetchPlay(text, voiceForLang(lang, voice), rate, onEnd);
}

/**
 * Speak a list of sentences sequentially, one /tts call per sentence (SPEC:
 * TTS is always per-sentence). Every call uses `lang`'s voice. Stoppable via
 * stopAllSpeech()/stopEdgeSpeech(): the loop aborts when its token goes stale.
 * @returns {Promise<boolean>} true if at least one sentence played
 */
export async function speakSentencesViaEdge(sentences, {
  voice, lang, rate, onSentence, onEnd,
} = {}) {
  const list = (sentences || []).map((s) => (s || "").trim()).filter(Boolean);
  if (!apiBase() || !list.length) { onEnd?.(); return false; }
  stopEdgeSpeech();                 // cancel anything prior + bump token
  const myToken = seqToken;         // claim the current generation
  const voiceName = voiceForLang(lang, voice);
  let playedAny = false;
  for (let i = 0; i < list.length; i += 1) {
    if (seqToken !== myToken) return playedAny;   // stopped/superseded
    onSentence?.(i, list.length);
    // eslint-disable-next-line no-await-in-loop
    const ok = await new Promise((resolve) => {
      edgeFetchPlay(list[i], voiceName, rate, () => resolve(true))
        .then((started) => { if (!started) resolve(false); });
    });
    if (seqToken !== myToken) return playedAny;
    if (ok) playedAny = true;
    else break;                     // a failed sentence stops the run
  }
  if (seqToken === myToken) onEnd?.();
  return playedAny;
}

/** Stop all runtime speech (browser + Edge proxy + any sequence). */
export function stopAllSpeech() {
  stopBrowserSpeech();
  stopEdgeSpeech();
}

/**
 * Resolve playback: bundled clips vs Edge TTS based on user preference.
 * @returns {{ kind:'segment', segment } | { kind:'edge', lang, text } | null}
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
