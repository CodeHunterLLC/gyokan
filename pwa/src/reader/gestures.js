/** Tap / double-tap / long-press for reader chunks (mobile + desktop). */
export const DOUBLE_TAP_MS = 450;
export const LONG_PRESS_MS = 520;

export function createGestureController({ onSingle, onDouble, onLongPress }) {
  let longTimer = null;
  let longFired = false;
  let pendingSingle = null;
  let lastTapTime = 0;
  let lastTapKey = null;

  function clearSingle() {
    if (pendingSingle) {
      clearTimeout(pendingSingle);
      pendingSingle = null;
    }
  }

  return {
    pointerProps: {
      onPointerDown: () => {
        longFired = false;
        longTimer = setTimeout(() => {
          longFired = true;
          clearSingle();
          onLongPress?.();
        }, LONG_PRESS_MS);
      },
      onPointerUp: () => clearTimeout(longTimer),
      onPointerLeave: () => clearTimeout(longTimer),
      onPointerCancel: () => clearTimeout(longTimer),
    },
    /** @param {string} key shared within one chunk so double-tap works across tokens */
    tap(key, payload) {
      if (longFired) return;
      const now = Date.now();
      if (now - lastTapTime < DOUBLE_TAP_MS && lastTapKey === key) {
        clearSingle();
        lastTapTime = 0;
        lastTapKey = null;
        onDouble?.(payload);
        return;
      }
      lastTapTime = now;
      lastTapKey = key;
      clearSingle();
      pendingSingle = setTimeout(() => {
        pendingSingle = null;
        if (!longFired) onSingle?.(payload);
      }, DOUBLE_TAP_MS);
    },
    cancelPending() {
      clearSingle();
      clearTimeout(longTimer);
    },
  };
}
