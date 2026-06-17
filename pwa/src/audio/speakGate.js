/** One playback at a time — collapse double-click / gesture duplicate fires. */
export const SPEAK_COOLDOWN_MS = 500;

let lastSpeakAt = 0;

/** @returns {boolean} true if this speak should proceed */
export function takeSpeakGate() {
  const now = Date.now();
  if (now - lastSpeakAt < SPEAK_COOLDOWN_MS) return false;
  lastSpeakAt = now;
  return true;
}

export function resetSpeakGate() {
  lastSpeakAt = 0;
}
