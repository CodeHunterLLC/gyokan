import React from "react";
import { paragraphRuns } from "../script.js";

export default function Paragraph({ tokens, mode, density, onTapToken }) {
  const runs = paragraphRuns(tokens, mode, density);
  return (
    <p className="para">
      {runs.map((r) => {
        const cls = r.token ? "tok tok-tappable" : "tok";
        const tap = r.token ? () => onTapToken(r.token) : undefined;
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
