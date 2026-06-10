import React, { useRef } from "react";
import { paragraphRuns } from "../script.js";

const LONG_PRESS_MS = 500;

export default function Paragraph({ tokens, mode, density, onTapToken, onLongPress, highlighted, playable, onPlay }) {
  const runs = paragraphRuns(tokens, mode, density);
  const timer = useRef(null);
  const fired = useRef(false);

  function down() {
    fired.current = false;
    if (!onLongPress) return;
    timer.current = setTimeout(() => {
      fired.current = true;
      onLongPress();
    }, LONG_PRESS_MS);
  }
  function cancel() {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
  }

  return (
    <p
      className={highlighted ? "para para-playing" : "para"}
      data-testid="para"
      onPointerDown={down}
      onPointerUp={cancel}
      onPointerLeave={cancel}
      onPointerCancel={cancel}
      onContextMenu={(e) => { e.preventDefault(); onLongPress && onLongPress(); }}
    >
      {playable && (
        <button className="play-btn" aria-label="play paragraph"
                onClick={(e) => { e.stopPropagation(); onPlay(); }}>♪</button>
      )}
      {runs.map((r) => {
        const cls = r.token ? "tok tok-tappable" : "tok";
        const tap = r.token
          ? () => { if (!fired.current) onTapToken(r.token); }
          : undefined;
        if (r.type === "ruby") {
          return (
            <ruby key={r.key} className={cls} onClick={tap} data-testid="tok">
              {r.text}<rt>{r.reading}</rt>
            </ruby>
          );
        }
        return (
          <span key={r.key} className={cls} onClick={tap} data-testid="tok">
            {r.text}
          </span>
        );
      })}
    </p>
  );
}
