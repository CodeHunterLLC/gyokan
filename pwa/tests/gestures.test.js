import { describe, expect, it, vi } from "vitest";
import { createGestureController, DOUBLE_TAP_MS } from "../src/reader/gestures.js";

describe("createGestureController", () => {
  it("single tap fires after delay", () => {
    vi.useFakeTimers();
    const onSingle = vi.fn();
    const g = createGestureController({ onSingle, onDouble: vi.fn() });
    g.tap("k", { token: "a" });
    expect(onSingle).not.toHaveBeenCalled();
    vi.advanceTimersByTime(DOUBLE_TAP_MS + 1);
    expect(onSingle).toHaveBeenCalledWith({ token: "a" });
    vi.useRealTimers();
  });

  it("double tap fires speak not lookup", () => {
    vi.useFakeTimers();
    const onSingle = vi.fn();
    const onDouble = vi.fn();
    const g = createGestureController({ onSingle, onDouble });
    g.tap("k", { token: "a" });
    g.tap("k", { token: "a" });
    vi.advanceTimersByTime(DOUBLE_TAP_MS + 1);
    expect(onDouble).toHaveBeenCalled();
    expect(onSingle).not.toHaveBeenCalled();
    vi.useRealTimers();
  });
});
