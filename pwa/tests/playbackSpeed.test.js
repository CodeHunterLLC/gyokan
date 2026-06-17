import { describe, expect, it, beforeEach } from "vitest";
import { getPlaybackSpeed, setPlaybackSpeed } from "../src/audio/playbackSpeed.js";

describe("playbackSpeed", () => {
  beforeEach(() => localStorage.clear());

  it("defaults to 1.0 and persists", () => {
    expect(getPlaybackSpeed()).toBe(1.0);
    setPlaybackSpeed(0.75);
    expect(getPlaybackSpeed()).toBe(0.75);
  });

  it("ignores invalid rates", () => {
    setPlaybackSpeed(0.33);
    expect(getPlaybackSpeed()).toBe(1.0);
  });
});
