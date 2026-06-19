import React from "react";
import { paragraphRuns } from "../script.js";

/** Stable per-token identity within a paragraph (char_start is unique). */
export function jpTokenKey(paragraphId, token) {
  return `jp:${paragraphId}:${token.char_start}`;
}

/** Japanese paragraph (or sentence) — each token is a single-click target.
 * First click selects + looks up; clicking the already-selected token speaks it
 * (handled by the parent via onWord). */
export default function Paragraph({
  tokens, mode, density, highlighted, paragraphId, selectedKey, onWord,
}) {
  const runs = paragraphRuns(tokens, mode, density);
  return (
    <p className={highlighted ? "para para-playing" : "para"} data-testid="para">
      {runs.map((r) => {
        if (!r.token) {
          return (
            <span key={r.key} className="tok" data-testid="tok">{r.text}</span>
          );
        }
        const key = jpTokenKey(paragraphId, r.token);
        const cls = `tok tok-tappable${key === selectedKey ? " tok-selected" : ""}`;
        const props = {
          className: cls,
          "data-testid": "tok",
          onClick: (e) => {
            e.stopPropagation();
            onWord(key, r.token, paragraphId, "jp");
          },
        };
        if (r.type === "ruby") {
          return (
            <ruby key={r.key} {...props}>{r.text}<rt>{r.reading}</rt></ruby>
          );
        }
        return <span key={r.key} {...props}>{r.text}</span>;
      })}
    </p>
  );
}
