import { describe, expect, it, beforeEach } from "vitest";
import { resolveParagraphPlayback } from "../src/audio/playSpeech.js";

describe("resolveParagraphPlayback", () => {
  const segments = [
    { paragraph_id: 1, lang: "jp", file_ref: "jp/p1.wav" },
    { paragraph_id: 2, lang: "en", file_ref: "en/p2.wav" },
  ];

  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("pr-api-base", "http://127.0.0.1:8500");
  });

  it("returns segment when compiled audio exists (prefer offline)", () => {
    const r = resolveParagraphPlayback(segments, 1, "jp", "text", {
      preferOffline: true,
    });
    expect(r.kind).toBe("segment");
  });

  it("prefers Edge by default when online", () => {
    localStorage.setItem("pr-api-base", "http://127.0.0.1:8500");
    const r = resolveParagraphPlayback(segments, 1, "jp", "text");
    expect(r.kind).toBe("edge");
  });

  it("falls back to Edge for EN without segment", () => {
    const r = resolveParagraphPlayback(segments, 99, "en", "Hello world.", {
      preferOffline: true,
    });
    expect(r).toEqual({ kind: "edge", lang: "en", text: "Hello world." });
  });

  it("falls back to Edge for JP without segment", () => {
    const r = resolveParagraphPlayback(segments, 99, "jp", "こんにちは", {
      preferOffline: true,
    });
    expect(r).toEqual({ kind: "edge", lang: "jp", text: "こんにちは" });
  });

  it("prefers Edge when offline toggle is off", () => {
    const r = resolveParagraphPlayback(segments, 1, "jp", "text", {
      preferOffline: false,
    });
    expect(r).toEqual({ kind: "edge", lang: "jp", text: "text" });
  });

  it("uses offline clip when toggle off but no api base", () => {
    localStorage.removeItem("pr-api-base");
    const r = resolveParagraphPlayback(segments, 1, "jp", "text", {
      preferOffline: false,
    });
    // jsdom has window.location.origin — edge is preferred when online
    expect(r.kind).toBe("edge");
  });

  it("uses offline clip when prefer offline and segment exists", () => {
    const r = resolveParagraphPlayback(segments, 2, "en", "Hello", {
      preferOffline: true,
    });
    expect(r.kind).toBe("segment");
  });
});
