import { describe, expect, it, vi } from "vitest";
import { resetSpeakGate, takeSpeakGate, SPEAK_COOLDOWN_MS } from "../src/audio/speakGate.js";

describe("takeSpeakGate", () => {
  it("allows first speak and blocks duplicate within cooldown", () => {
    vi.useFakeTimers();
    resetSpeakGate();
    expect(takeSpeakGate()).toBe(true);
    expect(takeSpeakGate()).toBe(false);
    vi.advanceTimersByTime(SPEAK_COOLDOWN_MS);
    expect(takeSpeakGate()).toBe(true);
    vi.useRealTimers();
  });
});
