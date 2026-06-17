import React from "react";
import { paragraphRuns } from "../script.js";

/** Japanese paragraph — tokens receive tap bindings from parent chunk. */
export default function Paragraph({ tokens, mode, density, highlighted, bindToken }) {
  const runs = paragraphRuns(tokens, mode, density);

  return (
    <p
      className={highlighted ? "para para-playing" : "para"}
      data-testid="para"
    >
      {runs.map((r) => {
        const cls = r.token ? "tok tok-tappable" : "tok";
        const extra = r.token ? bindToken(r.token) : {};
        if (r.type === "ruby") {
          return (
            <ruby key={r.key} className={cls} data-testid="tok" {...extra}>
              {r.text}<rt>{r.reading}</rt>
            </ruby>
          );
        }
        return (
          <span key={r.key} className={cls} data-testid="tok" {...extra}>
            {r.text}
          </span>
        );
      })}
    </p>
  );
}
