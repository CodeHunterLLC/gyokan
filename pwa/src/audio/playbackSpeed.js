import { SPEEDS } from "./segments.js";

const KEY = "pr-playback-speed";

/** Shared speed for offline clips and Edge TTS (audiobar selector). */
export function getPlaybackSpeed() {
  const v = Number(localStorage.getItem(KEY));
  return SPEEDS.includes(v) ? v : 1.0;
}

export function setPlaybackSpeed(rate) {
  if (!SPEEDS.includes(rate)) return;
  localStorage.setItem(KEY, String(rate));
}

export { SPEEDS };
